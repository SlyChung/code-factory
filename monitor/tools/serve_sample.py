#!/usr/bin/env python3
"""Dev server for the fleet monitor front end.

Serves static/ at / and /static/..., GET /api/snapshot returns
samples/fleet-monitor-handoff/sample-snapshot.json untouched but for a `factory` block appended as its last key (the
samples' roster and owner, read from the samples themselves, which the page names and orders things by), and GET /events is a FAKE SSE source that replays a
scripted, deterministic sequence of events built from that sample. Binds 127.0.0.1 only.
Writes no file, ever.

    python3 tools/serve_sample.py [--port 8765] [--replay-interval 3] [--enable-handled] [--scenario subagents|long-tool|context|lanes] [--halted]

POST /api/mail/{id}/handled is BUILT but OFF by default: without --enable-handled it answers
403 {"error": "handled POST is disabled"} and changes nothing. With it, a body {"handled": true|false} updates the
message IN MEMORY (handled, handled_at), answers the updated message, makes /api/snapshot reflect it, and
broadcasts a `mail` event to every connected /events client. Errors: 404 unknown id, 400 bad JSON or body, 413 body
over 1 KB. Restarting the server restores the sample's own state (the file is never modified).

--scenario subagents replaces the scripted replay with the subagent acceptance run: the sample's first trade
spawns two subagents in parallel, one in the background, and one is interrupted. The events are NOT hand-written:
the scenario feeds protocol v1.2 wire lines to the real collector Fleet (collector/agent_ingest.py) under a fake
clock and streams what it emits, so the page shows what the collector would send. It plays once per connection;
reconnect to see it again. --replay-interval scales its timing (3 = the nominal speed).

--scenario long-tool (stage 1) plays one long tool call the same way (protocol v1.3 wire lines through the real Fleet):
the sample's second trade started `Bash` 130 s before the page opened and has sent nothing since, so it reads "running Bash 2m 10s"
(working, not stale) beside the sample's stale `pdf_extract`; 20 s in, the call ends and the agent goes idle.

--scenario lanes (v16.6) sends the sample's agents once as `agent` events, each with the line its lane says it is on
(`on`), built by the collector's own lane_line.build from invented inputs (the board sample's tasks and queue, a work
package, a letter waiting, a conformance note, a few ledger minutes).

--moment history (stage 4) serves the snapshot at the history sample's moment: every time in the sample snapshot
(agents, their 15-minute histories, mail) moved so its `now` is Sun 11 Oct 19:18:04, and its usage replaced by the
history sample's (47.9 %, burn 0.62 %/h, the hourly series from its points). The two samples are of the same simulated
fleet at different moments, so this is the moment the Lanes and History references show, and where the
History acceptance numbers hold (pace 44.7 %, +3.2 pts ahead, projects 93 %, needs 0.48 %/h, reset in 3d 9h). Without
it the snapshot is served byte for byte, as before.

--history-week (stage 4, for the 7 d and "This week" spans) extends the 24-hour sample history back over 8 days: its
calls, segments and runs are repeated a day earlier each time, and the weekly usage before it is drawn with the same
time-of-day shape: the current week from 0 at its start up to the sample's first reading, the previous week from 0 up to
88 % at the reset. SYNTHETIC: for screenshots and trying the History view, not data.

--awaiting (item 7) serves the item 7 sample, sample-snapshot-merged.json, instead: the base sample with every agent's
`awaiting` list, each message's `asks` and sources.letters merged in, at Fri 09 Oct 09:01:42. With
--moment history its times move like the base sample's, and the history store also holds the
sample-history-owed.json owed spans (moved by the same whole minutes), so /api/history returns `owed`.

GET /api/board and GET /api/roadmap (v11) serve samples/fleet-monitor-board/sample-board.json and sample-roadmap.json byte
for byte: the board sample as the collector builds it (tools/board_sample.py), at Fri 30 Oct 12:00. SYNTHETIC.

GET /api/work (v19.5) serves samples/fleet-monitor-work/sample-work.json byte for byte: the work document as
collector/work_source.py builds it (tools/work_sample.py), at Fri 20 Nov 12:00. SYNTHETIC.

GET /api/places (v21.7) serves samples/fleet-monitor-places/sample-places.json byte for byte: the Places document as
bin/placelog.py builds it (tools/places_sample.py), at Tue 22 Dec 14:10. SYNTHETIC.

GET /api/efficiency (v15) serves the collector's own Efficiency document over a SYNTHETIC ledger (sample_efficiency: 35
days of rows for the sample's agents before its now, invented records and meter readings), with ?from=&to= as the
collector; its timeline (the roadmap sample's goals as bands, SAMPLE_RELEASES as ticks, a trial and a model change) is
also on every GET /api/history, and ?from=all starts History at the first record kept, as collector.py does.

GET /api/health (mail health) serves the mail health sample, sample-mail-health.json, 07 Sep to Mon 12 Oct noon, with
full dates, `sample: true`, `recomputed_at` 03:00 and `open: null` on the days the sample marks
as having no record; ?from=YYYY-MM-DD&to=YYYY-MM-DD narrows the days. --moment health moves the snapshot (and its usage
times) so the clock reads Mon 12 Oct 12:00:00, the moment the Health references show. SYNTHETIC: counts only. Its
`floor` block (v18.2, the review of #35) is invented too: an order stuck, two findings, the day's counts; and the
Board's orders carry their stages from samples/fleet-monitor-board/floor/orders.json.

--halted (V20, H5) serves a halted factory: the snapshot (Lanes, Health's top line, every time axis) and GET
/api/health carry the halt block, built in memory through the collector's own reader (collector/halt_source.py, the
record as {file name: text}): halted by the owner three hours before the served now, "the update is built"; a
finished halt the day before (an hour and a half, no reason); the watcher's entry naming the first trade still working
past the grace (no session is interrupted: the kit interrupts nothing). Health's watcher block gains a silence and the
alarm raised inside the halt, held by Health's own rule (health_source.hold_doc), and a silence from before it, still red. SYNTHETIC.
Without it nothing changes.

--scenario context (stage 2) gives every sample agent its context as "tokens / limit": the token figures of the v2
Lanes reference (vault 256k / 400k ... the first memory agent — / 500k) are sent as protocol v1.3 `context` lines through the real
Fleet, and the `context_*` fields the Fleet builds are laid onto copies of the sample's agents, sent once as `agent`
events (the sample itself carries no tokens and no limits). Nothing else about the agents changes.

The /events replay (dev only; a real collector replaces it):
  * one independent replay per connection: it stays quiet for one interval, then sends one scripted step every
    interval, forever; a `: ping` comment line goes out every PING_INTERVAL seconds in between.
  * the script is in build_script(); each loop starts from the sample's state (the last step puts every agent it
    touched back, the removed subagent is gone) so the loop can run for ever.
  * timestamps: an event sent S seconds after the connection opened carries sample.now + S (the sample's own
    UTC offset). The page loads /api/snapshot and opens /events together, so its synced clock (snapshot.now
    plus time since the fetch) and these stamps agree to within the page's load time; after a reconnect the page
    re-fetches the snapshot (sample.now again) and the replay restarts from S = 0, so they agree again.
"""
import argparse
import copy
import datetime
import json
import mimetypes
import os
import queue
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "collector"))
_bytecode, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # this tool writes no file, not even a .pyc
import agent_ingest  # noqa: E402  (stdlib only; used by the subagent scenario)
import factory_site  # noqa: E402  (stdlib only; the sample's factory: its roster, owner and old names)
import history_store  # noqa: E402  (stdlib only; GET /api/history from an in-memory store)
import health_source  # noqa: E402  (stdlib only; the ?from=&to= range of GET /api/health, as the collector)
import efficiency_source  # noqa: E402  (stdlib only; GET /api/efficiency and the timeline, as the collector)
import halt_source  # noqa: E402  (stdlib only; V20, H5: --halted, through the collector's own reader)
sys.dont_write_bytecode = _bytecode

STATIC = os.path.join(ROOT, "static")
SNAPSHOT = os.path.join(ROOT, "samples", "fleet-monitor-handoff", "sample-snapshot.json")
SAMPLE_HISTORY = os.path.join(ROOT, "samples", "fleet-monitor-handoff-v2", "sample-history.json")
SAMPLE_BOARD = os.path.join(ROOT, "samples", "fleet-monitor-board")   # v11: sample-board.json, sample-roadmap.json
SAMPLE_PLACES = os.path.join(ROOT, "samples", "fleet-monitor-places", "sample-places.json")   # v21.7: tools/places_sample.py --write
SAMPLE_WORK = os.path.join(ROOT, "samples", "fleet-monitor-work", "sample-work.json")   # v19.5: tools/work_sample.py --write
SAMPLE_WORK_LISTS = os.path.join(ROOT, "samples", "fleet-monitor-work", "sample-work-lists.json")   # v22.3 (K8): --lists
WITH_LISTS = False
AWAITING_SNAPSHOT = os.path.join(ROOT, "samples", "fleet-monitor-item7-awaiting", "sample-snapshot-merged.json")
OWED_HISTORY = os.path.join(ROOT, "samples", "fleet-monitor-item7-awaiting", "sample-history-owed.json")
HEALTH_SAMPLE = os.path.join(ROOT, "samples", "fleet-monitor-mail-health", "sample-mail-health.json")
HEALTH_MOMENT = "2026-10-12T12:00:00-04:00"     # the mail health sample's "today at noon" (--moment health)
HEALTH_RECOMPUTED = "2026-10-12T03:00:00-04:00"  # its nightly recompute
SAMPLE_ZONE = "EST5EDT"   # the samples' offsets (UTC-4 in summer, UTC-5 in winter): the zone they were drawn in
HOST = "127.0.0.1"

REPLAY_INTERVAL = 3.0  # seconds between scripted events, and the quiet time before the first (--replay-interval)
PING_INTERVAL = 15.0   # seconds between ": ping" comment lines
NEW_SUBAGENT = "label_threads"   # the subagent of the first trade that appears and is later removed (not in the sample)
NEW_MAIL_ID = "msg-0419"                      # the message that arrives (not in the sample); re-sent each loop
REQUEST_TIMEOUT = 10.0                        # seconds a client may stall while sending a request; not applied to /events
MAX_BODY = 1024                               # bytes; a larger POST body gets 413
HANDLED_ROUTE = re.compile(r"^/api/mail/([^/]+)/handled$")
REPLY_ROUTE = re.compile(r"^/api/mail/([^/]+)/reply$")      # v17.1 (K5): answered in memory; no file is written
DISABLED = {"error": "handled POST is disabled"}

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


def resolve_static(rel):
    """Map a URL-relative path to a file inside static/, or None. Refuses traversal and symlink escapes."""
    if "\x00" in rel or "\\" in rel:
        return None
    parts = [p for p in rel.split("/") if p != ""]
    if any(p in (".", "..") for p in parts):
        return None
    path = os.path.realpath(os.path.join(STATIC, *parts))
    if path != STATIC and not path.startswith(STATIC + os.sep):
        return None
    return path if os.path.isfile(path) else None


# ---------------------------------------------------------------- the fake event script

def load_sample(awaiting=False):
    with open(AWAITING_SNAPSHOT if awaiting else SNAPSHOT, "rb") as f:
        snap = json.loads(f.read().decode("utf-8"))
    snap.pop("_note", None)
    return snap


def sample_roster():
    """[(name, kind)] of the sample snapshot's top-level agents, in order: the factory the samples were drawn for. The
    scenarios name agents by place in it: three core agents, two trades, two daemons, two memory agents."""
    return [(a["name"], a["kind"]) for a in load_sample()["agents"] if a.get("kind") != "subagent"]


def sample_owner():
    """The owner's mailbox in the samples: the last routing group of the mail health sample."""
    with open(HEALTH_SAMPLE, "rb") as f:
        return json.loads(f.read().decode("utf-8"))["groups"][-1]


ROSTER = [name for name, _ in sample_roster()]
SAMPLE_CORE_TYPES = ("vault", "planner", "inspector")   # v19.3: the samples' second core agent is the planner


def sample_type(name, kind):
    """A sample agent's factory type: the core agents by their place, everyone else a trade."""
    return SAMPLE_CORE_TYPES[ROSTER.index(name)] if kind == "core" else "trade"
TRADE_A, TRADE_B, DAEMON_A, DAEMON_B, MEMORY_A, MEMORY_B = ROSTER[3:9]
NEW_SUBAGENT_ID = TRADE_A + "/" + NEW_SUBAGENT


def old_names(roster):
    """The history sample's names from before the agents were renamed, by rule: <name>_prior, memory_<name> and
    <name>_daemon were <name>, and a plural name was once singular."""
    out = {}
    for name in roster:
        out.update({name + "_prior": name, "memory_" + name: name, name + "_daemon": name})
        if name.endswith("s"):
            out[name[:-1]] = name
    return out


WAITING_STALE_DAYS = 7     # v16.1: monitor.waiting_stale_days; --waiting-stale-days changes it, to see the toggle


def sample_site():
    """The samples' factory as a collector site: the board then names and orders things exactly as the samples do."""
    roster = [(name, kind, sample_type(name, kind)) for name, kind in sample_roster()]
    owner = sample_owner()
    return factory_site.Site(owner=owner, roster=roster, aliases=old_names(ROSTER), timezone=SAMPLE_ZONE,
                             waiting_stale_days=WAITING_STALE_DAYS)


RENAME = old_names(ROSTER)   # the history sample uses the pre-rename names; the board uses the roster's


REPLY_BLOCK = {"enabled": True, "max_chars": 8000, "default": "awareness, no action",
               "openings": ["a fix in your repo", "a decision", "awareness, no action", "a reply", "a vault update"]}


def sample_mail_edges(now_iso):
    """v17.5, the review of #26 (item 4): a few mail-graph links in the toy factory's names, so the Mail screen's graph
    can be seen without a factory: one with unread letters, one older than mail_old_hours (red), one two-way pair (a
    loop), and one to the owner. SYNTHETIC: counts and times only, as the collector sends them."""
    now = datetime.datetime.fromisoformat(now_iso)

    def at(minutes):
        return (now - datetime.timedelta(minutes=minutes)).isoformat()

    def edge(frm, to, letters):
        unread = [t for t, u in letters if u]
        return {"from": frm, "to": to, "count": len(letters), "unread": len(unread), "read": len(letters) - len(unread),
                "owed": len(letters), "oldest": at(letters[0][0]), "oldest_unread": at(unread[0]) if unread else None,
                "letters": [{"t": at(m), "unread": u, "owed": True} for m, u in letters]}
    return [edge("vault", sample_site().owner, [(60 * 30, False)]),
            edge("parcels", "vault", [(90, True)]),
            edge("vault", "parcels", [(45, False)]),
            edge("orchestrator", "pipeworks", [(37, False), (30, False), (20, True), (10, False), (9, False),
                                                (8, False), (7, False), (6, False), (2, True)]),
            edge("orchestrator", "sandpit", [(2, True)])]


def with_factory(raw, reply=False):
    """The sample file's bytes with the samples' factory block appended as the last key (and, v17.1, the Reply box's
    block when Handled is on; v17.5, the sample mail-graph links); the rest byte for byte."""
    block = json.dumps(sample_site().block(), ensure_ascii=False).encode("utf-8")
    end = raw.rstrip().rfind(b"}")
    tail = b',\n  "reply": ' + json.dumps(REPLY_BLOCK).encode("utf-8") if reply else b""
    edges = json.dumps(sample_mail_edges(json.loads(raw)["now"]), ensure_ascii=False).encode("utf-8")
    # the review of #37 (item 5): an "I'm here" window that is not open, so the header's bar can be looked at
    here = json.dumps({"open": False, "since": None, "until": None, "told": 0, "filed": 0, "lengths": [30, 60, 120],
                       "agents": [name for name, _ in sample_roster()]}, ensure_ascii=False).encode("utf-8")
    return (raw[:end].rstrip() + b',\n  "factory": ' + block + tail + b',\n  "mail_edges": ' + edges +
            b',\n  "here": ' + here + b"\n}\n")


def frame(event, data):
    """One SSE message: `event:` and a single-line `data:` (compact JSON), ended by a blank line."""
    return "event: %s\ndata: %s\n\n" % (event, json.dumps(data, separators=(",", ":"), ensure_ascii=False))


def build_script(sample):
    """The scripted steps, in order. Each step is a function now_iso -> [(event, data), ...]; nothing here reads
    the clock or randomness, so the same sample and the same now_iso give the same events. Every agent and message
    is a copy of the sample's shapes."""
    agents = {a["id"]: a for a in sample["agents"]}

    def get(agent_id):
        return copy.deepcopy(agents[agent_id])

    def touched(agent, now, **changes):
        agent.update(changes)
        agent["last_update"] = now
        return agent

    def tool_change(now):
        a = touched(get(TRADE_A + "/gmail_ingest"), now, tool="Read")
        a["history"]["tool_calls"].append(now)
        return [("tool_call", {"id": a["id"], "t": now, "tool": "Read"}), ("agent", a)]

    def task_done(now):
        a = get(TRADE_A + "/attachment_store")
        a["task"]["done"] += 1
        return [("agent", touched(a, now))]

    def context_crosses_70(now):
        return [("agent", touched(get(TRADE_A), now, context_pct=72))]

    mem = {}  # the instants the working -> waiting and appear steps happened, for the steps that follow them

    def to_waiting(now):
        mem["waiting_from"] = now
        a = get("inspector")
        a["history"]["segments"][-1]["to"] = now
        a["history"]["segments"].append({"state": "waiting", "from": now, "to": None})
        return [("agent", touched(a, now, state="waiting", state_since=now))]

    def to_working(now):
        a = get("inspector")
        a["history"]["segments"][-1]["to"] = mem.get("waiting_from", now)
        a["history"]["segments"].append({"state": "waiting", "from": mem.get("waiting_from", now), "to": now})
        a["history"]["segments"].append({"state": "working", "from": now, "to": None})
        return [("agent", touched(a, now, state_since=now))]

    def new_subagent(now, tool, context_pct, done):
        a = get(TRADE_A + "/gmail_ingest")
        a.update({"id": NEW_SUBAGENT_ID, "name": NEW_SUBAGENT, "parent": TRADE_A, "kind": "subagent",
                  "state": "working", "tool": tool, "context_pct": context_pct, "state_since": mem["sub_since"],
                  "last_update": now, "waiting_message_id": None,
                  "task": {"title": "Relabel skipped threads archive-2026-10 to archive/2026-10", "done": done, "total": 4},
                  "history": {"segments": [{"state": "working", "from": mem["sub_since"], "to": None}],
                              "tool_calls": [mem["sub_since"]]}})
        return a

    def subagent_appears(now):
        mem["sub_since"] = now
        return [("agent", new_subagent(now, "Grep", 8, 0))]

    def subagent_progress(now):
        return [("agent", new_subagent(now, "Bash", 11, 3))]

    def usage_update(now):
        u = copy.deepcopy(sample["usage"])
        u["used_pct"] = round(u["used_pct"] + 0.3, 1)
        u["burn_pct_per_h_3h"] = 0.71
        return [("usage", u)]

    def mail_arrives(now):
        m = copy.deepcopy(sample["mail"][0])
        m.update({"id": NEW_MAIL_ID, "subject": "Relabel finished, 17 threads moved", "tag": "fyi",
                  "received_at": now, "handled": False, "handled_at": None,
                  "body_md": "All 17 skipped threads now carry archive/2026-10.\n\nNothing further needed."})
        return [("mail", m)]

    def subagent_removed(now):
        return [("agent_removed", {"id": NEW_SUBAGENT_ID})]

    def reset_and_heartbeat(now):
        """Put every touched agent and the usage back as in the sample, and re-stamp last_update on every agent
        that was working at the sample's now (an age-only change: it must not flash) so the board does not drift
        into stale while the loop runs. pdf_extract (stale in the sample) and non-working agents are left alone."""
        out = []
        sample_now = datetime.datetime.fromisoformat(sample["now"])
        for a in sample["agents"]:
            a = copy.deepcopy(a)
            lu = datetime.datetime.fromisoformat(a["last_update"])
            if a["state"] == "working" and (sample_now - lu).total_seconds() <= 60:
                a["last_update"] = now
                out.append(("agent", a))
        u = copy.deepcopy(sample["usage"])
        out.append(("usage", u))
        return out

    return [tool_change, task_done, context_crosses_70, to_waiting, to_working, subagent_appears, subagent_progress,
            usage_update, mail_arrives, subagent_removed, reset_and_heartbeat]


SCENARIOS = ("subagents", "long-tool", "context", "lanes")
# (agent id, context_tokens or None, context_limit) as the v2 Lanes reference shows them; the second memory agent is
# not in the reference
CONTEXT_FIGURES = (("vault", 256000, 400000), ("orchestrator", 164000, 400000), ("inspector", 112000, 400000),
                   (TRADE_A, 148000, 400000), (TRADE_A + "/gmail_ingest", 88000, 400000),
                   (TRADE_A + "/attachment_store", 60000, 400000), (TRADE_B, 48000, 400000),
                   (TRADE_B + "/pdf_extract", 284000, 400000), (DAEMON_A, 36000, 400000), (DAEMON_B, 76000, 400000),
                   (MEMORY_A, None, 500000), (MEMORY_B, 124000, 400000))
CONTEXT_KEYS = ("context_pct", "context_tokens", "context_limit", "context_limit_kind")


def build_subagent_scenario(sample, scale=1.0):
    """The subagent acceptance run as a timeline of (seconds after connect, event, data).

    The first trade spawns two subagents in parallel (A in the foreground, B in the background) while its own loop then
    goes idle; A and B update on their own; B is interrupted; A finishes. Each line is a protocol v1.2 wire line
    fed to the real collector Fleet under a fake clock, so the events are exactly what the collector would emit.
    Nothing here reads the real clock or the network."""
    base = datetime.datetime.fromisoformat(sample["now"])
    epoch0, tz = base.timestamp(), base.tzinfo
    out, now = [], [0.0]

    def iso(ts):
        return datetime.datetime.fromtimestamp(ts, tz).replace(microsecond=0).isoformat()

    fleet = agent_ingest.Fleet(lambda e, d: out.append((now[0], e, copy.deepcopy(d))), iso, clock=lambda: epoch0 + now[0])

    def at(t, *lines):
        now[0] = t * scale
        fleet.ingest([json.dumps(dict(v=1, session="sim-" + TRADE_A, **ln)).encode("utf-8") for ln in lines])

    A, B = "sim-a", "sim-b"
    at(0.5, {"event": "hello", "agent": TRADE_A, "model": "Sonnet"}, {"event": "state", "state": "working"},
       {"event": "context", "context_pct": 37, "tokens": {"input": 52000, "output": 3100}})
    at(1.0, {"event": "tool", "tool": "Agent"})
    at(1.3, {"event": "subagent_start", "subagent": A, "name": "Explore", "task": "Scan the inbox for receipts"},
       {"event": "subagent_start", "subagent": B, "name": "general-purpose", "task": "Relabel skipped threads"})
    at(1.6, {"event": "state", "state": "idle"})        # the parent's loop ends; its subagents keep it working
    at(2.0, {"event": "tool", "tool": "Grep", "subagent": A},
       {"event": "context", "context_pct": 8, "tokens": {"input": 16000, "output": 400}, "subagent": A})
    at(2.6, {"event": "tool", "tool": "Bash", "subagent": B},
       {"event": "context", "context_pct": 11, "tokens": {"input": 22000, "output": 650}, "subagent": B})
    at(3.2, {"event": "task", "title": "Read the inbox", "done": 0, "total": 3, "subagent": A})
    at(3.8, {"event": "tool", "tool": "Read", "subagent": A},
       {"event": "context", "context_pct": 14, "tokens": {"input": 28000, "output": 900}, "subagent": A})
    at(4.4, {"event": "task", "title": "Move 17 threads", "done": 1, "total": 4, "subagent": B},
       {"event": "tool", "tool": "Bash", "subagent": B})
    at(5.2, {"event": "tool", "tool": "Grep", "subagent": A}, {"event": "task", "title": "Read the inbox", "done": 2, "total": 3, "subagent": A})
    at(6.0, {"event": "subagent_stop", "subagent": B})  # interrupted: its row lingers 8 s on the page, then collapses
    at(7.4, {"event": "tool", "tool": "Write", "subagent": A},
       {"event": "task", "title": "Read the inbox", "done": 3, "total": 3, "subagent": A})
    at(8.6, {"event": "subagent_stop", "subagent": A})
    return out


def build_long_tool_scenario(sample, scale=1.0):
    """Stage 1 acceptance: one agent runs one long tool (protocol v1.3 `tool` with `call`, then `tool_done`), fed to
    the real collector Fleet under a fake clock. Times are seconds after connect; the negative ones happened before the
    page opened and are sent at once."""
    base = datetime.datetime.fromisoformat(sample["now"])
    epoch0, tz = base.timestamp(), base.tzinfo
    out, now = [], [0.0]

    def iso(ts):
        return datetime.datetime.fromtimestamp(ts, tz).replace(microsecond=0).isoformat()

    fleet = agent_ingest.Fleet(lambda e, d: out.append((now[0], e, copy.deepcopy(d))), iso, clock=lambda: epoch0 + now[0])

    def at(t, *lines):
        now[0] = t * scale
        fleet.ingest([json.dumps(dict(v=1, session="sim-" + TRADE_B, **ln)).encode("utf-8") for ln in lines])

    at(-131, {"event": "hello", "agent": TRADE_B, "model": "Sonnet"}, {"event": "state", "state": "working"},
       {"event": "task", "title": "Re-extract the Q3 statements", "done": 2, "total": 5})
    at(-130, {"event": "tool", "tool": "Bash", "call": 1})
    at(20, {"event": "tool_done", "call": 1})
    at(21, {"event": "state", "state": "idle"})
    return out


def build_context_scenario(sample, scale=1.0):
    """Stage 2: the sample's agents with "tokens / limit", the context fields built by the real Fleet from v1.3 lines."""
    base = datetime.datetime.fromisoformat(sample["now"])
    epoch0, tz = base.timestamp(), base.tzinfo
    fleet = agent_ingest.Fleet(lambda e, d: None, lambda ts: datetime.datetime.fromtimestamp(ts, tz).isoformat(),
                               clock=lambda: epoch0)

    def send(session, *lines):
        fleet.ingest([json.dumps(dict(v=1, session=session, **ln)).encode("utf-8") for ln in lines])

    tok = {"input": 0, "output": 0}
    for aid, tokens, limit in CONTEXT_FIGURES:
        top, _, sub = aid.partition("/")
        ctx = {"event": "context", "tokens": tok, "context_limit": limit, "context_limit_kind": "compaction"}
        if tokens is not None:
            ctx.update(context_tokens=tokens, context_pct=round(tokens * 100 / limit))
        sid = "sim-" + top
        if not sub:
            send(sid, {"event": "hello", "agent": top}, ctx)
        else:
            send(sid, {"event": "subagent_start", "subagent": sub, "name": sub}, dict(ctx, subagent=sub))
    send("sim-" + MEMORY_A, {"event": "bye"})   # the first memory agent is offline in the sample: its last limit stays
    built = {a["id"]: a for a in fleet.agents()}
    out = []
    for a in sample["agents"]:
        if a["id"] in built:
            a = copy.deepcopy(a)
            a.update({k: built[a["id"]][k] for k in CONTEXT_KEYS})
            out.append((0.3 * scale, "agent", a))
    return out


def build_lanes_scenario(sample, scale=1.0):
    """v16.6 (K2): the sample's agents, each with the line its lane says it is on, built by the collector's own
    lane_line.build from invented inputs: the board sample's tasks and run queue, a work package, a letter waiting, a
    conformance note and a few ledger minutes. Sent once as `agent` events; nothing else about the agents changes."""
    import lane_line
    base = datetime.datetime.fromisoformat(sample["now"])
    now, tz = base.timestamp(), base.tzinfo
    with open(os.path.join(SAMPLE_BOARD, "sample-board.json"), "rb") as f:
        board = json.loads(f.read().decode("utf-8"))
    tasks = {t["id"]: {"state": t["state"], "orders": t["orders"]} for t in board["tasks"]}
    vault, orch, insp = ROSTER[:3]
    roster = {vault: "vault", orch: "orchestrator", insp: "inspector", TRADE_A: "trade", TRADE_B: "trade"}
    active = {TRADE_A: [(now - 3 * 3600, None, "p1-t10-builders")], orch: [(now - 5400, None, "p1-t4-builders")]}
    packages = [{"box": TRADE_A, "tasks": ["p1-t10-builders"], "ask": "a work package: the tests stage", "t": now - 3 * 3600},
                {"box": TRADE_A, "tasks": ["p1-t10-builders"], "ask": "a work package: the code stage", "t": now - 1800}]
    inbox = [{"box": TRADE_B, "name": "2026-10-28-%s-t9-old-test-list.md" % TRADE_A}]
    minute = int(now // 60)
    ledger = [{"minute": minute - m, "agent": who, "sub": sub, "activity": act} for who, sub, act, ms in (
        (TRADE_A, "", "code", range(1, 13)), (TRADE_B, "", "mail", range(2, 5)), (orch, "", "mail", range(1, 3)),
        (insp, "", "review", range(1, 9)), (vault, "", "spec", range(3, 20)))
        for m in ms]
    for a in sample["agents"]:
        if a.get("kind") == "subagent":
            ledger += [{"minute": minute - m, "agent": a["parent"], "sub": a["name"], "activity": "tests"} for m in range(1, 5)]
    lines = lane_line.build(sample["agents"], active=active, tasks=tasks, roster=roster, work_packages=packages,
                            inbox=inbox, waiting=board.get("queue") or [], ledger=ledger,
                            conformance={"p1-t4-builders": now - 600}, now=now,
                            iso=lambda t: datetime.datetime.fromtimestamp(t, tz).isoformat())
    return [(0.3 * scale, "agent", dict(copy.deepcopy(a), on=lines[a["id"]])) for a in sample["agents"]]


def moved(sample, new, usage=False):
    """A copy of the sample snapshot with every agent and mail time moved by the same amount so `now` is `new`; with
    usage=True the usage times too. Agent states and ages are unchanged."""
    delta = new - datetime.datetime.fromisoformat(sample["now"])

    def mv(iso):
        return None if iso is None else (datetime.datetime.fromisoformat(iso) + delta).isoformat()

    snap = copy.deepcopy(sample)
    snap["now"] = new.isoformat()
    for a in snap["agents"]:
        a["last_update"], a["state_since"] = mv(a["last_update"]), mv(a["state_since"])
        for e in a.get("awaiting") or []:
            e["since"] = mv(e["since"])
        h = a.get("history") or {}
        for sg in h.get("segments", []):
            sg["from"], sg["to"] = mv(sg["from"]), mv(sg["to"])
        h["tool_calls"] = [mv(t) for t in h.get("tool_calls", [])]
    for m in snap["mail"]:
        m["received_at"], m["handled_at"] = mv(m["received_at"]), mv(m.get("handled_at"))
    if usage:
        u = snap["usage"]
        for k in ("week_start", "reset_at", "observed_at"):
            if k in u:
                u[k] = mv(u[k])
        for p in u.get("series_hourly") or []:
            p["t"] = mv(p["t"])
    return snap


def load_health(path=HEALTH_SAMPLE):
    """The mail health sample as /api/health serves it: its MM-DD dates made full
    2026 dates, a day whose open items read 0 with oldest 0 made `open: null` (no record: the sample writes 0 where the
    collector has none), `sample: true` and the nightly recompute time."""
    with open(path, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))

    def full(d):
        return d if len(d) == 10 else "2026-" + d

    for r in doc["days"]:
        r["d"] = full(r["d"])
        if r.get("open") == 0 and r.get("oldest") == 0:
            r["open"], r["oldest"] = None, None
    for w in doc["wos"]:
        w["a"], w["b"] = full(w["a"]), full(w["b"])
    for u in doc["upgrades"]:
        u["d"] = full(u["d"])
    doc["sample"] = True
    doc["recomputed_at"] = HEALTH_RECOMPUTED
    doc["sources"] = {"mail": {"ok": True, "unknown_moves": 0}}
    return v18_2_health(v17_11_health(doc))


def v18_2_health(doc):
    """The review of #35 (item 10), SYNTHETIC: the floor's lines, so they can be looked at: an order two windows at one
    stage, a finding about a letter and one about an order (each standing until its cause is gone), today's counts."""
    names = [n for n, _ in sample_roster()]
    trade = names[3 % len(names)]
    doc["floor"] = {
        "stuck": [{"order": "wo13", "task": "p1-t5-builders", "stage": "tests out", "waits_on": trade,
                   "since": "2026-10-10T09:00:00-04:00"}],
        "days": [{"d": "2026-10-11", "acted": 7, "left": 1, "stalled": 0},
                 {"d": "2026-10-12", "acted": 3, "left": 1, "stalled": 1}],
        "findings": [
            {"letter": "2026-10-09-inspector-t9-tests-accepted.md", "since": "2026-10-09T15:40:00-04:00",
             "what": "tests accepted names no order of p1-t9-builders with the inspector at tests commit 4e5f6a7: nothing released"},
            {"letter": "wo17", "since": "2026-10-12T10:00:00-04:00",
             "what": "wo17, issued for p1-t10-builders 26 h ago, has no work order filed: dispatch it or withdraw it "
                     "(`factory order withdraw wo17`)"}]}
    return doc


HALT_WHY = "the update is built"     # V20 (H5), --halted


def sample_halt(now_iso):
    """V20 (H5), SYNTHETIC: the halt record as `factory halt` keeps it, {file name: text}, relative to the served now:
    halted three hours before it, a finished halt of an hour and a half the day before. No interrupted session: the
    kit interrupts nothing (H-8 of the halt review); who still works past the grace is the watcher's (halt_pokes)."""
    now = datetime.datetime.fromisoformat(now_iso).astimezone(datetime.timezone.utc)
    z = lambda d: (now - d).strftime("%Y-%m-%dT%H:%M:%SZ")      # noqa: E731
    h = datetime.timedelta(hours=1)
    return {"halt.json": json.dumps({"since": z(3 * h), "why": HALT_WHY, "now": False}),
            "spans.jsonl": json.dumps({"halted": z(27 * h), "resumed": z(25.5 * h), "why": None, "now": False}) + "\n"}


def halt_pokes(now_iso):
    """V20 halt review (H-8), SYNTHETIC: the watcher's own entry, past the halt's ten-minute grace, naming the one session
    still working (bin/fleetwatch.halt_pass's "halt working")."""
    now = datetime.datetime.fromisoformat(now_iso).astimezone(datetime.timezone.utc)
    names = [n for n, _ in sample_roster()]
    return [{"kind": "halt working", "since": (now - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "agents": [names[3 % len(names)]], "t": now.timestamp() - 2.75 * 3600}]


def halt_watch(now_iso):
    """V20 (H5), SYNTHETIC: the watcher's block on a halted morning: a silence and the fleet alarm raised inside the halt
    (held), and a silence from before it (still red)."""
    now = datetime.datetime.fromisoformat(now_iso)
    at = lambda hours: (now - datetime.timedelta(hours=hours)).isoformat()      # noqa: E731
    names = [n for n, _ in sample_roster()]
    return {"ceiling": None, "nolane": [], "down": [], "cleared": None, "alarm_cmd": None, "watcher": None,
            "fresh_cancelled": [],
            "alarm": {"line": "2 of 9 sessions have not answered since " + at(1.5)[11:16], "since": at(1.5), "cause": None},
            "silent": [{"agent": names[5 % len(names)], "since": at(3.5)}, {"agent": names[3 % len(names)], "since": at(1.5)}]}


def halt_block(now_iso):
    """The halt block the collector serves (halt_source.block) for sample_halt, in the served now's zone."""
    now = datetime.datetime.fromisoformat(now_iso)
    return halt_source.block(sample_halt(now_iso), now.timestamp(), now.tzinfo, pokes=halt_pokes(now_iso))


V17_11_OUTLIER = 6      # v17.11 (K8): the sixth-last working day has ten times the median day's files (K2's ceiling)
HEALTH_NOW = "2026-10-12T12:00:00-04:00"


def v17_11_health(doc):
    """v17.11 (K8), SYNTHETIC: what the release's Health items need to be looked at without a factory. A day of ten
    times the letter files (K2); 40 stuck letters for one agent (K1); 30 wrong-format rows, letters only, with the
    header each one found (K3, K4); #30's follow-up 3: an idle, a between-jobs and a mid-job compaction, and each
    agent's idle compaction as its settings render it."""
    names = [n for n, _ in sample_roster()]
    trade, other, orch = names[3 % len(names)], names[4 % len(names)], names[1 % len(names)]
    wd = [r for r in doc["days"] if r.get("wd") and not r.get("today")]
    if len(wd) > V17_11_OUTLIER:
        median = sorted(r["files"] for r in wd)[len(wd) // 2]
        day = wd[-V17_11_OUTLIER]
        day["dist"] = round(day["dist"] * 10 * median / max(1, day["files"]))
        day["files"] = 10 * median
    doc.setdefault("now", HEALTH_NOW)
    noon = datetime.datetime.fromisoformat(HEALTH_NOW)
    doc["stuck"] = [{"agent": trade, "letter": "2026-10-%02d-%s-clock-t%d-note-%d.md" % (1 + i % 9, orch, 2 + i % 7, i),
                     "pokes": 3, "since": (noon - datetime.timedelta(hours=12 + i * 9)).isoformat()} for i in range(40)]
    rows = []
    for i in range(30):
        day = "2026-10-%02d" % (12 - i % 10)
        sender, to, found = ((trade, orch, "YAML front matter") if i % 5 else (other, names[0], "no header"))
        rows.append({"d": day, "sender": sender, "to": to, "mail_id": None, "found": found})
    doc["formatLetters"] = sorted(rows, key=lambda r: r["d"], reverse=True)
    doc["compactions"] = [
        {"day": "2026-10-12", "agent": names[0], "idle": 1, "between": 1, "mid": 1, "fresh": 1,
         "mid_at": [{"at": "10:41", "before": 182000, "after": 64000}]},
        {"day": "2026-10-11", "agent": orch, "idle": 0, "between": 2, "mid": 0, "fresh": 0, "mid_at": []}]
    doc["idle_compaction"] = [{"agent": names[0], "enabled": True, "min_tokens": 150000},
                              {"agent": orch, "enabled": None, "min_tokens": None}]
    return doc


def v17_11_board(doc):
    """v17.11 (K8), SYNTHETIC: the Board's run requests as K7 draws them: a batch of five with one held, a sequence of
    two across batches with its second step held, and 40 handled this week, three of them failed, denied or refused in the last day."""
    now = datetime.datetime.fromisoformat(doc["now"]).timestamp()
    base = doc["queue"][0] if doc.get("queue") else {}

    def req(n, slug, batch, frm, purpose, hours, after=None, held=None, root=False):
        r = dict(base, id="2026-10-30-%s-t6-%s" % (frm, slug), task="p1-t6-builders", wo=None, **{"from": frm},
                 purpose=purpose, user="root" if root else "amelia", root=root, date="2026-10-30", output=None,
                 notify=None, owner_test=False, batch=batch, t=now - hours * 3600, number=n)
        if after:
            r["after"], r["held"] = after, held or []
        return r
    extra = [req(61, "migrate", "p1-clock2-tidy", "pipeworks", "migrate the ledger's tables to the new key", 5, root=True),
             req(62, "reindex", "p1-clock2-tidy", "pipeworks", "reindex the store after the migration", 5, after=["run61"],
                 held=[{"after": "run61", "why": "which is waiting"}]),
             req(63, "vacuum", "p1-clock2-tidy", "parcels", "vacuum the ledger's database", 4),
             req(64, "warm", "p1-clock2-tidy", "parcels", "warm the read cache for the morning batch", 4),
             req(65, "report", "p1-clock2-tidy", "pipeworks", "write the close report from the ledger's figures for the "
                 "inspector and attach the load test's results", 3),
             req(66, "seed", "fix", "parcels", "seed the test clock", 2),
             req(67, "replay", "p1-clock3-open", "parcels", "replay last week's ticks against the seeded clock", 1,
                 after=["run66"], held=[{"after": "run66", "why": "which is waiting"}])]
    # #32's follow-up 3: as read_queue gives them: run62 is held by run61 (same batch) and run67 by run66 (a sequence
    # across batches), both still waiting, so the head reads "2 held"
    doc["queue"] = list(doc.get("queue") or []) + extra
    held = sum(1 for q in doc["queue"] if q.get("held"))
    doc["queue_counts"] = {"waiting": len(doc["queue"]) - held, "held": held}
    handled = list(doc.get("handled") or [])
    for i in range(40):
        verdict = {2: "ran, exit 1", 5: "denied: not now, the store is busy", 9: "refused: its check failed"}.get(i, "ran, exit 0")
        handled.append({"id": "2026-10-%02d-pipeworks-t3-step-%d" % (30 - i // 8, i), "task": "p1-t3-builders",
                        "from": "pipeworks" if i % 2 else "parcels", "date": "2026-10-%02d" % (30 - i // 8),
                        "verdict": verdict, "t": now - (1 + i) * 3600 * (1 if i < 10 else 4), "number": 20 + i})
    doc["handled"] = handled
    return doc


def v17_11_efficiency(doc):
    """v17.11 (K8), SYNTHETIC: a day of ten times the tokens (K2's ceiling) and #30's follow-up 3: wake-ups, a third of
    which did nothing."""
    days = doc.get("days") or []
    if len(days) > 8:
        d = days[-6]
        d["by"] = {k: v * 10 for k, v in (d.get("by") or {}).items()}
    agents = doc.get("agents") or []
    fleet = {"wakeups": 0, "nothing": 0, "cost": 0, "share": None}
    out = {}
    for i, a in enumerate(agents):
        w = 9 + 3 * i
        n = w // 3
        cost = 40000 * n
        out[a["agent"]] = {"wakeups": w, "nothing": n, "cost": cost, "share": round(cost / max(1, a.get("weighted") or 1), 3)}
        a["wakeups"] = out[a["agent"]]
        fleet["wakeups"] += w
        fleet["nothing"] += n
        fleet["cost"] += cost
    doc["wakeups"] = {"agents": out, "fleet": fleet}
    return doc


def at_history_moment(sample):
    """The sample snapshot moved to the history sample's moment (--moment history): every agent and mail time shifted
    by the same amount so `now` is the history's now + 4 s (the references' clock reads 19:18:04), the usage replaced
    by the history sample's. Agent states and ages are unchanged."""
    with open(SAMPLE_HISTORY, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    snap = moved(sample, datetime.datetime.fromisoformat(doc["now"]) + datetime.timedelta(seconds=4))
    pts = doc["usage"]["points"]
    series, last = [], None
    for p in pts:
        t = datetime.datetime.fromisoformat(p["t"]).timestamp()
        if last is None or t - last >= 3600:
            series.append({"t": p["t"], "used_pct": p["used_pct"], "source": "meter"})
            last = t
    snap["usage"] = {"used_pct": pts[-1]["used_pct"], "target_pct": doc["week"]["target_pct"],
                     "week_start": doc["week"]["start"], "reset_at": doc["week"]["reset_at"],
                     "burn_pct_per_h_3h": doc["usage"]["burn_pct_per_h_3h"], "series_hourly": series,
                     "observed_at": pts[-1]["t"], "source": "meter"}
    return snap


# v15: the sample Efficiency document. SYNTHETIC: a ledger, records and meter readings drawn from a seeded generator
# for the sample's agents over the LEDGER_DAYS before the sample's now, fed to the collector's own EfficiencySource, so
# the document, its ?from=&to= and the timeline (the roadmap sample's goals as bands, SAMPLE_RELEASES as ticks, a trial
# and a model change as marks) are the real code's. Invented values only.
LEDGER_DAYS = 35
SAMPLE_RELEASES = [{"d": "2026-09-21", "short": "v2.9.0", "name": "The run queue"},
                   {"d": "2026-10-02", "short": "v2.9.2", "name": "Shorter ids"},
                   {"d": "2026-10-02", "short": "v2.9.1", "name": "Console fixes"}]


def sample_routes(sample):
    """v15.4 (K2): a RoutesSource over a SYNTHETIC mail folder (made once, in a temporary folder, removed at exit): about
    thirty letters a day among the sample's agents, the owner and a design session, for four weeks to the sample's now,
    under three installs (SAMPLE_RELEASES' days, at noon). The collector's own code counts them."""
    import atexit
    import random
    import routes_source
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="routes-sample-")
    atexit.register(shutil.rmtree, tmp, True)
    root = os.path.join(tmp, "correspondence")
    record = os.path.join(tmp, "installs.jsonl")
    with open(record, "w") as h:
        for u in sorted(SAMPLE_RELEASES, key=lambda u: (u["d"], u["short"])):
            at = {"v2.9.1": "T13:00:00Z", "v2.9.2": "T21:00:00Z"}.get(u["short"], "T16:00:00Z")     # one day, eight hours apart
            h.write(json.dumps({"at": u["d"] + at, "day": u["d"], "from": None, "release": u["short"],
                                "releases": [u["short"]], "commit": None, "downgrade": False}) + "\n")
    factory_site.SITE.installs = record
    now = datetime.datetime.fromisoformat(sample["now"])
    rng = random.Random(15.4)
    names = ROSTER + [sample_owner()]
    senders = names + ["design_session"]
    for back in range(28, -1, -1):
        day = (now - datetime.timedelta(days=back)).date()
        n = 0 if day.weekday() == 6 else rng.randint(18, 40)
        for i in range(n):
            frm = rng.choice(senders)
            to = rng.choice([x for x in names if x != frm])
            folder = os.path.join(root, to, *(["handled"] if rng.random() < 0.7 else []))
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "%s-%s-letter-%02d.md" % (day.isoformat(), frm, i))
            with open(path, "w") as h:
                h.write("synthetic\n")
            t = datetime.datetime(day.year, day.month, day.day, rng.randint(7, 22), rng.randint(0, 59),
                                  tzinfo=now.tzinfo).timestamp()
            if t < now.timestamp():
                os.utime(path, (t, t))
    return routes_source.RoutesSource(root, now.tzinfo, clock=lambda: now.timestamp())


class SampleLedger:
    """What EfficiencySource reads from a history store, over fixed rows: ledger_rows, meter_samples, size."""

    def __init__(self, rows, samples, tools=(), contexts=(), runs=()):
        self.rows, self.samples = rows, samples
        self.tools, self.contexts, self.runs = list(tools), list(contexts), list(runs)

    def _within(self, items, key, frm, to):
        lo = -float("inf") if frm is None else frm
        hi = float("inf") if to is None else to
        return [x for x in items if lo <= key(x) < hi]

    def tool_rows(self, frm=None, to=None):          # v18.3 (K4): the vault's calls by tool name
        return self._within(self.tools, lambda x: x["minute"] * 60.0, frm, to)

    def context_rows(self, frm=None, to=None):
        return self._within(self.contexts, lambda x: x["t"], frm, to)

    def run_rows(self, frm=None, to=None):
        return self._within(self.runs, lambda x: x["t0"], frm, to)

    def ledger_rows(self, frm=None, to=None):
        lo = -float("inf") if frm is None else frm
        hi = float("inf") if to is None else to
        return [r for r in self.rows if lo <= r["minute"] * 60.0 < hi]

    def meter_samples(self):
        return list(self.samples)

    def mark_fitted(self, frm, to):
        """v16.7 (K2): as the store marks them: the sample's rows the fit covers are no longer estimated."""
        for r in self.rows:
            if frm // 60 <= r["minute"] <= to // 60 + 1:
                r["estimated"] = 0

    def size(self):
        return {"since": self.rows[0]["minute"] * 60.0 if self.rows else None, "ledger_rows": len(self.rows), "bytes": None}


def vault_work_sample(rows, day0, now, days=7):
    """v18.3 (K4), SYNTHETIC: the vault's last week of work with its workers, so "The vault's work" can be looked at:
    its own calls by tool name, its context, a scribe, a mail clerk and a reader sent most days (one scribe a day with no
    shell call: no check line), and the oldest day with no worker at all. Adds the workers' ledger rows to rows; its own
    random source, so the rest of the sample is unchanged. -> (tools, contexts, runs)."""
    import random
    rng = random.Random(183)
    vault = ROSTER[0]
    tools, contexts, runs = [], [], []
    for back in range(days - 1, -1, -1):
        day = (day0 - datetime.timedelta(days=back)).timestamp()
        if day + 18 * 3600 > now:
            continue
        m = int(day // 60) + 9 * 60
        for name, n in (("Read", rng.randint(20, 40)), ("Grep", rng.randint(5, 12)), ("Glob", rng.randint(1, 4)),
                        ("Edit", rng.randint(2, 8)), ("Write", rng.randint(0, 3)), ("Bash", rng.randint(1, 4)),
                        ("Agent", 0 if back == days - 1 else rng.randint(3, 6)), ("TodoWrite", rng.randint(0, 2))):
            if n:
                tools.append({"minute": m + rng.randint(0, 480), "agent": vault, "sub": "", "tool": name, "n": n})
        for h in (9.5, 12, 15.5):
            contexts.append({"agent": vault, "t": day + h * 3600, "tokens": rng.randint(60, 170) * 1000})
        if back == days - 1:
            continue                                   # the oldest day: no worker, so it reads zero
        for i, (sub, model, k) in enumerate((("scribe", "Sonnet", 2), ("mail-clerk", "Haiku", 1), ("reader", "Haiku", 1))):
            for j in range(k):
                t0 = day + (10 + 2 * i + j) * 3600
                runs.append({"row": vault + "/" + sub, "parent": vault, "name": sub, "t0": t0, "t1": t0 + 600,
                             "calls": rng.randint(4, 12), "w": 0, "outcome": "done"})
                if sub == "scribe" and j == 0:
                    tools.append({"minute": int(t0 // 60) + 5, "agent": vault, "sub": sub, "tool": "Bash", "n": 1})
                q = rng.uniform(0.5, 1.5)
                rows.append({"minute": int(t0 // 60), "agent": vault, "sub": sub, "model": model, "activity": "spec",
                             "task": None, "input": int(300 * q), "output": int(900 * q), "cache_read": int(12000 * q),
                             "cache_write": int(1500 * q), "calls": rng.randint(4, 12), "starts": 0,
                             "weighted_only": 0, "w": None})
    return tools, contexts, runs


def sample_efficiency(sample):
    """An EfficiencySource over a SYNTHETIC ledger ending at the sample's now (see LEDGER_DAYS)."""
    import random
    import zoneinfo
    rng = random.Random(15)
    tz = zoneinfo.ZoneInfo(SAMPLE_ZONE)
    now = datetime.datetime.fromisoformat(sample["now"]).timestamp()
    week_start = datetime.datetime.fromisoformat(sample["usage"]["week_start"]).timestamp()
    day0 = datetime.datetime.fromtimestamp(now, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    subs = {}
    for a in sample["agents"]:
        if a.get("kind") == "subagent" and a.get("parent"):
            subs.setdefault(a["parent"], []).append(a["name"])
    trades = [TRADE_A, TRADE_B]
    who = [(ROSTER[0], "Opus", 0.5), (ROSTER[1], "Opus", 0.7), (ROSTER[2], "Sonnet", 0.6),
           (TRADE_A, "Sonnet", 1.4), (TRADE_B, "Sonnet", 1.1), (DAEMON_A, "Haiku", 0.3)]
    acts = {"trade": [("code", 5), ("tests", 3), ("orientation", 2), ("mail", 1), ("setup", 1)],
            "core": [("mail", 4), ("spec", 3), ("review", 2), ("orientation", 1), ("other", 1)]}
    switch = now - 10 * 86400.0                      # TRADE_B moves to Haiku ten days ago (a model change)
    rows, proven, done, mistakes, task_n = [], [], [], [], [100]
    for back in range(LEDGER_DAYS, -1, -1):
        day = day0 - datetime.timedelta(days=back)
        dstr = day.date().isoformat()
        for agent, model, scale in who:
            is_trade = agent in trades
            task = None
            rework = is_trade and rng.random() < 0.25
            for i, minute in enumerate(range(9 * 60, 18 * 60, 10)):
                t = day.timestamp() + minute * 60.0
                if t > now:
                    break
                if is_trade and (task is None or rng.random() < 0.03):
                    task_n[0] += 1
                    task = "p1-t%d-builders" % task_n[0]
                act = "startup" if i == 0 else rng.choices(*zip(*acts["trade" if is_trade else "core"]))[0]
                if rework and act in ("code", "tests") and minute > 15 * 60:
                    act = "rework"
                m = "Haiku" if agent == TRADE_B and t >= switch else model
                n = scale * rng.uniform(0.5, 1.5)
                rows.append({"minute": int(t // 60), "agent": agent, "sub": "", "model": m, "activity": act,
                             "task": task if is_trade and act not in ("startup", "mail") else None,
                             "input": int(800 * n), "output": int(1500 * n), "cache_read": int(40000 * n),
                             "cache_write": int(3000 * n), "calls": rng.randint(1, 6), "starts": 1 if i == 0 else 0,
                             "weighted_only": 0, "w": None})
                for sub in (subs.get(agent, []) if is_trade and i % 6 == 3 else []):
                    rows.append(dict(rows[-1], sub=sub, activity=rng.choice(["code", "tests", "review"]), starts=0,
                                     input=int(300 * n), output=int(600 * n), cache_read=int(15000 * n)))
            if is_trade and day.timestamp() <= now:
                k = rng.randint(1, 3)
                for _ in range(k):
                    done.append({"day": dstr, "task": "p1-t%d-builders" % rng.randint(100, task_n[0]), "agent": agent})
                    proven.append({"day": dstr, "task": done[-1]["task"], "agent": agent, "n": rng.randint(1, 4)})
                if rework:
                    mistakes.append({"kind": rng.choice(["tests rejected", "done not accepted", "run failed"]),
                                     "agent": agent, "sub": "", "task": task, "t": day.timestamp() + 15 * 3600.0})
    tools, contexts, runs = vault_work_sample(rows, day0, now)      # v18.3 (K4)
    rows.sort(key=lambda r: r["minute"])
    tw = dict(history_store.TOKEN_WEIGHT)
    mw = {k.lower(): v for k, v in history_store.MODEL_WEIGHT.items()}
    mw["default"] = history_store.DEFAULT_MODEL_WEIGHT
    import efficiency
    per_min = {}
    for r in rows:
        per_min[r["minute"]] = per_min.get(r["minute"], 0.0) + efficiency.weigh(r, tw, mw)
    for r in rows:                                     # v16.7 (K2): every row's w, from the price ratios, estimated
        r.update(w=history_store.row_weight(r["model"], (r["input"], r["output"], r["cache_read"], r["cache_write"])),
                 estimated=1, no_usage=0)
    samples, used, last = [], 0.0, None
    t = rows[0]["minute"] * 60.0
    while t <= now:                                    # hourly readings: 0.9 points a million, 0.05 an hour, noise
        reset = week_start + 7 * 86400.0 * (1 + (t - week_start) // (7 * 86400.0))
        if last is not None and reset != last:
            used = 0.0
        used += 0.9 * sum(per_min.get(m, 0.0) for m in range(int((t - 3600) // 60) + 1, int(t // 60) + 1)) / 1e6
        used += 0.05 + rng.uniform(-0.01, 0.01)
        samples.append((t, round(used, 3), reset))
        last, t = reset, t + 3600.0
    with open(os.path.join(SAMPLE_BOARD, "sample-roadmap.json"), "rb") as f:
        goals = [dict(g, phase=g.get("phase")) for g in json.loads(f.read().decode("utf-8"))["goals"]]
    trials = [{"agent": TRADE_A, "sub": (subs.get(TRADE_A) or ["review"])[0], "during": "haiku", "before": "inherit",
               "start": now - 6 * 86400.0, "end": now - 2 * 86400.0}]
    roster = dict(zip(ROSTER[:3], SAMPLE_CORE_TYPES))  # the sample's vault, planner and inspector, by their type
    src = efficiency_source.EfficiencySource(None, None, None, roster, None, {}, None, tz,
                                             SampleLedger(rows, samples, tools, contexts, runs),
                                             clock=lambda: now, week_start=lambda: week_start, goals=lambda: goals,
                                             upgrades=lambda: SAMPLE_RELEASES, trials=lambda: trials)
    src.records = {"active": {}, "rework_from": {}, "proven": proven, "tasks_done": done, "mistakes": mistakes,
                   "history": {}, "done": {}}
    src.read_at = now                                  # the records are these: poll() never reads a vault
    return src


def load_sample_history(sample, week=False, owed=False):
    """An in-memory history store (the collector's own HistoryStore, so GET /api/history runs the real query) holding
    the sample-history.json sample: moved in time so its `now` is the snapshot's `now`, to the minute (the two samples are of
    the same simulated fleet), names mapped to the live roster (RENAME). The sample has calls per 15-minute bin;
    each bin's calls are spread evenly over its 15 minutes. Specialist runs become subagent rows `<parent>/<name>`
    working from start to end; a specialist bin flagged stale or wait becomes such a segment over the bin's last minute.
    Returns (store, doc): the doc is the sample with its times moved (stage 4 reads its usage points). Nothing is
    written to disk."""
    with open(SAMPLE_HISTORY, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    base = datetime.datetime.fromisoformat(sample["now"])
    tz = base.tzinfo
    shift = base.timestamp() - datetime.datetime.fromisoformat(doc["now"]).timestamp()
    shift -= shift % 60      # whole minutes, so the sample's bins stay on the minutes history is kept in

    def ts(iso):
        return datetime.datetime.fromisoformat(iso).timestamp() + shift

    def iso(t):
        return datetime.datetime.fromtimestamp(t, tz).replace(microsecond=0).isoformat()

    def ren(n):
        return RENAME.get(n, n)

    store = history_store.HistoryStore(":memory:", iso, clock=lambda: base.timestamp())
    frm, size = ts(doc["from"]), doc["bin_minutes"] * 60
    agents, segments, calls, runs = [], [], [], []

    usage = []

    def spread(row, counts, pts=0.0):
        """Calls spread evenly over each bin's minutes; the row's usage_pts as weighted tokens (1 pt = 1e6) in
        proportion to its calls, so the share of usage comes out as the sample's."""
        total = float(sum(counts)) or 1.0
        for i, c in enumerate(counts):
            for j in range(doc["bin_minutes"]):
                k = (c * (j + 1)) // doc["bin_minutes"] - (c * j) // doc["bin_minutes"]
                if k:
                    m = int((frm + i * size) // 60) + j
                    calls.append((m, row, k))
                    usage.append((m, row, int(round(pts * 1e6 * k / total))))

    for a in doc["agents"]:
        aid = ren(a["id"])
        agents.append((aid, a["kind"], None, aid, a["model"]))
        segments.extend((aid, s["state"], ts(s["from"]), None if s["to"] is None else ts(s["to"])) for s in a["segments"])
        spread(aid, a["calls"], a.get("usage_pts", 0.0))
    for g in doc["specialists"]:
        parent = ren(g["parent"])
        row = "%s/%s" % (parent, g["name"])
        agents.append((row, "subagent", parent, g["name"], "Haiku"))
        spread(row, g["calls"], g.get("usage_pts", 0.0))
        for r in g["run_list"]:
            t0, t1 = ts(r["start"]), None if r["end"] is None else ts(r["end"])
            runs.append((row, parent, g["name"], t0, t1, r["calls"], 0, r["outcome"]))
            segments.append((row, "working", t0, t1))
        for i, f in enumerate(g["flags"]):   # the sample says only "in this bin": its last minute flags it, no more
            if f in ("stale", "wait"):
                segments.append((row, "stale" if f == "stale" else "waiting", frm + (i + 1) * size - 60, frm + (i + 1) * size))
    wk = doc["week"]
    resets = ts(wk["reset_at"])
    samples = [(ts(p["t"]), p["used_pct"], "meter", resets) for p in doc["usage"]["points"]]
    if week:
        segments, calls, runs, samples = _tile_week(doc, frm, size, shift, segments, calls, runs, samples, ts)
        usage = usage + [(m - k * 1440, a, w) for k in range(1, 8) for m, a, w in usage]
    owed_rows = []
    if owed:     # item 7: the sample owed spans, on the same clock as the sample history. The second memory agent (after the first)
        # is not in the set-two sample; it gets a row, idle over the window, so its band shows.
        agents.append((MEMORY_B, "memory", None, MEMORY_B, "Sonnet"))
        segments.append((MEMORY_B, "idle", frm - 8 * 86400, None))
        with open(OWED_HISTORY, "rb") as f:
            for o in json.loads(f.read().decode("utf-8"))["owed"]:
                owed_rows.append((o["agent"], o["to"], ts(o["since"]), None if o["until"] is None else ts(o["until"])))
    store.load_rows(agents=agents, segments=segments, calls=calls, usage=usage, runs=runs, samples=samples, owed=owed_rows)
    moved = json.loads(json.dumps(doc))
    moved["now"], moved["from"], moved["to"] = iso(ts(doc["now"])), iso(ts(doc["from"])), iso(ts(doc["to"]))
    for p in moved["usage"]["points"]:
        p["t"] = iso(ts(p["t"]))
    return store, moved


def _tile_week(doc, frm, size, shift, segments, calls, runs, samples, ts):
    """--history-week: the sample day repeated back over 8 days, and a synthetic weekly usage curve before the sample
    with the sample's time-of-day burn shape (see the module docstring). Deterministic."""
    day, days = 86400, 8
    first = frm
    segs2, calls2, runs2 = list(segments), list(calls), list(runs)
    for k in range(1, days):
        off = k * day
        segs2 += [(a, st, t0 - off, (first if t1 is None else t1) - off) for a, st, t0, t1 in segments if t0 - off >= first - days * day]
        calls2 += [(m - off // 60, a, n) for m, a, n in calls]
        runs2 += [(r[0], r[1], r[2], r[3] - off, (r[3] + 600 if r[4] is None else r[4]) - off, r[5], 0, "done") for r in runs]
    burn = doc["usage"]["burn_pts"]
    weight = lambda t: 0.02 + burn[int(((t - first) % day) // size)]   # the sample's burn by time of day

    def curve(t_from, t_to, v_from, v_to, resets):
        steps = max(1, int((t_to - t_from) // 300))
        w = [weight(t_from + i * 300) for i in range(steps)]
        total, acc, out = sum(w), 0.0, []
        for i in range(steps):
            out.append((t_from + i * 300, round(v_from + (v_to - v_from) * acc / total, 4), "meter", resets))
            acc += w[i]
        return out

    week_start, reset = ts(doc["week"]["start"]), ts(doc["week"]["reset_at"])
    first_v = samples[0][1]
    prev = curve(max(week_start - 7 * day, first - days * day), week_start, 0.0, 88.0, week_start)
    prev = [(t, v * 1.0, src, r) for t, v, src, r in prev if t >= first - days * day]
    cur = curve(week_start, first, 0.0, first_v, reset)
    return segs2, calls2, runs2, prev + cur + samples


class Replay:
    """The clock of one /events connection: sample.now plus the seconds since it opened."""

    def __init__(self, sample, clock=time.monotonic):
        self.base = datetime.datetime.fromisoformat(sample["now"])
        self.clock = clock
        self.start = clock()

    def now_iso(self):
        t = self.base + datetime.timedelta(seconds=self.clock() - self.start)
        return t.replace(microsecond=0).isoformat()


class Handler(BaseHTTPRequestHandler):
    server_version = "FleetSample/5"

    def setup(self):
        self.timeout = getattr(self.server, "request_timeout", REQUEST_TIMEOUT)
        super().setup()

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except TimeoutError:
            self.close_connection = True  # a stalled client: just close

    def _send(self, code, body, ctype, head=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _file(self, path, head):
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "text/javascript"):
            ctype += "; charset=utf-8"
        with open(path, "rb") as f:
            self._send(200, f.read(), ctype, head)

    def _events(self, head):
        """The fake SSE stream. One connection, one replay; ends when the client goes away or the server stops."""
        try:
            self._stream(head)
        except OSError:
            pass  # the client went away (broken pipe, reset), even before the headers: the normal end of a stream

    def _stream(self, head):
        self.connection.settimeout(None)  # the stream only writes; the request read timeout must not end it
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if head:
            return
        srv = self.server
        steps = build_script(srv.sample)
        replay = Replay(srv.sample)
        interval = srv.replay_interval
        ping_every = srv.ping_interval
        t0 = time.monotonic()
        timeline = None
        if srv.scenario == "subagents":   # events are due at fixed offsets; --replay-interval scales them
            timeline = build_subagent_scenario(srv.sample, interval / REPLAY_INTERVAL)
        elif srv.scenario == "long-tool":
            timeline = build_long_tool_scenario(srv.sample, interval / REPLAY_INTERVAL)
        elif srv.scenario == "context":
            timeline = build_context_scenario(srv.sample, interval / REPLAY_INTERVAL)
        elif srv.scenario == "lanes":
            timeline = build_lanes_scenario(srv.sample, interval / REPLAY_INTERVAL)
        next_step_at = t0 + (timeline[0][0] if timeline is not None else interval)
        next_ping_at = t0 + ping_every
        i = 0
        inbox = srv.subscribe()  # broadcasts (the handled POST) arrive here
        try:
            while not srv.stop.is_set():
                due = min(next_step_at, next_ping_at)
                out = []
                try:  # wake for a broadcast, for the next due item, or every 0.2 s to notice a stop
                    event, data = inbox.get(timeout=max(0.0, min(0.2, due - time.monotonic())))
                    out.append(frame(event, data))
                except queue.Empty:
                    pass
                now = time.monotonic()
                if now >= next_ping_at:
                    out.append(": ping\n\n")
                    next_ping_at += ping_every
                if timeline is not None:
                    while i < len(timeline) and t0 + timeline[i][0] <= now:
                        out.append(frame(timeline[i][1], timeline[i][2]))
                        i += 1
                    next_step_at = t0 + timeline[i][0] if i < len(timeline) else float("inf")
                elif now >= next_step_at:
                    for event, data in steps[i % len(steps)](replay.now_iso()):
                        if event == "mail":
                            data = srv.register_mail(data)  # keeps a handled state the viewer already set
                        out.append(frame(event, data))
                    i += 1
                    next_step_at += interval
                if out:
                    self.wfile.write("".join(out).encode("utf-8"))
                    self.wfile.flush()
        except OSError:
            pass  # the client went away (broken pipe, reset): that is the normal end of a stream
        finally:
            srv.unsubscribe(inbox)

    def _handle(self, head):
        raw = urlsplit(self.path).path
        if "%2f" in raw.lower() or "%5c" in raw.lower() or "%00" in raw:
            return self._send(400, b"bad path\n", "text/plain; charset=utf-8", head)
        path = unquote(raw)
        if path == "/api/snapshot":
            return self._send(200, self.server.snapshot_bytes(), "application/json; charset=utf-8", head)
        if path == "/api/history":
            code, doc = self.server.history_doc(urlsplit(self.path).query)
            return self._send(code, json.dumps(doc, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", head)
        if path == "/api/routes":
            code, doc = self.server.routes_doc(urlsplit(self.path).query)
            return self._send(code, json.dumps(doc, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", head)
        if path == "/api/efficiency":
            code, doc = self.server.efficiency_doc(urlsplit(self.path).query)
            return self._send(code, json.dumps(doc, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", head)
        if path == "/api/health":
            code, doc = self.server.health_doc(urlsplit(self.path).query)
            return self._send(code, json.dumps(doc, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", head)
        if path == "/api/devices":           # v17.11 (K8): Health's Devices panel, with no device and K5's phone route
            # V20 addendum (package 20, K1): the route carries the public port, 443 by default
            doc = {"now": time.time(), "devices": [], "route": {"public_host": None, "public_port": 443,
                                                               "port": self.server.server_address[1]}}
            return self._send(200, json.dumps(doc).encode("utf-8"), "application/json; charset=utf-8", head)
        if path == "/api/board":             # v17.11 (K8): the board sample, with the release's run requests laid over
            with open(os.path.join(SAMPLE_BOARD, "sample-board.json"), "rb") as f:
                doc = v17_11_board(json.loads(f.read().decode("utf-8")))
            return self._send(200, json.dumps(doc, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", head)
        if path in ("/api/board", "/api/roadmap", "/api/design"):     # v17.2: design, the board sample's gaps variant
            with open(os.path.join(SAMPLE_BOARD, "sample-%s.json" % path[len("/api/"):]), "rb") as f:
                return self._send(200, f.read(), "application/json; charset=utf-8", head)
        if path == "/api/work":              # v19.5 (K2): the one work document every screen reads
            with open(SAMPLE_WORK_LISTS if WITH_LISTS else SAMPLE_WORK, "rb") as f:
                return self._send(200, f.read(), "application/json; charset=utf-8", head)
        if path == "/api/places":            # v21.7: every place, on the board of the layout the owner agreed
            with open(SAMPLE_PLACES, "rb") as f:
                return self._send(200, f.read(), "application/json; charset=utf-8", head)
        if path == "/events":
            return self._events(head)
        if path == "/":
            target = resolve_static("index.html")
        elif path.startswith("/static/"):
            target = resolve_static(path[len("/static/"):])
        else:
            target = None
        if target is None:
            return self._send(404, b"not found\n", "text/plain; charset=utf-8", head)
        self._file(target, head)

    def do_GET(self):
        self._handle(False)

    def do_HEAD(self):
        self._handle(True)

    def _no(self):
        self._send(405, b"method not allowed\n", "text/plain; charset=utf-8")

    do_PUT = do_DELETE = do_PATCH = _no

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def do_POST(self):
        raw = urlsplit(self.path).path
        if "%2f" in raw.lower() or "%5c" in raw.lower() or "%00" in raw:
            return self._send(400, b"bad path\n", "text/plain; charset=utf-8")
        r = REPLY_ROUTE.match(unquote(raw))
        if r:
            return self._reply(r.group(1))
        m = HANDLED_ROUTE.match(unquote(raw))
        if not m:
            return self._no()
        srv = self.server
        # Off by default: refuse before reading or validating anything. The unread body is why we close.
        if not srv.handled_enabled:
            self.close_connection = True
            return self._json(403, DISABLED)
        msg_id = m.group(1)
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0:
            self.close_connection = True
            return self._json(400, {"error": "Content-Length required"})
        if length > MAX_BODY:
            self.close_connection = True
            return self._json(413, {"error": "body too large (limit %d bytes)" % MAX_BODY})
        body = self.rfile.read(length)
        if not srv.has_mail(msg_id):
            return self._json(404, {"error": "unknown message id"})
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self._json(400, {"error": "body is not valid JSON"})
        if not isinstance(data, dict) or not isinstance(data.get("handled"), bool):
            return self._json(400, {"error": 'body must be {"handled": true|false}'})
        self._json(200, srv.set_handled(msg_id, data["handled"]))

    def _reply(self, msg_id):
        """v17.1 (K5): the collector's Reply, answered in memory: nothing is written; a ticked reply marks the letter
        handled as the Handled button does."""
        srv = self.server
        self.close_connection = True
        if not srv.handled_enabled:
            return self._json(403, {"error": "replies are off (monitor.handled)"})
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0 or length > 40000:
            return self._json(413 if length > 0 else 400, {"error": "a reply is at most 8000 characters"})
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self._json(400, {"error": "body is not valid JSON"})
        if not srv.has_mail(msg_id):
            return self._json(404, {"error": "unknown message id"})
        if not isinstance(data, dict) or not isinstance(data.get("body"), str) or not data["body"].strip():
            return self._json(400, {"error": "the reply is empty"})
        if data.get("handled", True):
            srv.set_handled(msg_id, True)
        self._json(200, {"written": "(the sample server writes no file)", "poke": "not poked: the sample server",
                         "handled": "moved" if data.get("handled", True) else "left"})

    def log_request(self, code="-", size="-"):
        sys.stderr.write("%s %s\n" % (self.command or "-", code))   # METHOD and STATUS only, never the path

    def log_error(self, fmt, *args):
        pass

    def log_message(self, fmt, *args):
        pass


class Server(ThreadingHTTPServer):
    """Carries the replay settings; server_close() also ends any open /events streams. Handler errors that
    escape are collected in .errors (and still printed) so a test can assert there were none."""

    daemon_threads = True

    def __init__(self, addr, handler, replay_interval, ping_interval, handled_enabled=False,
                 request_timeout=REQUEST_TIMEOUT, scenario=None, moment="snapshot", history_week=False, awaiting=False,
                 halted=False):
        self.stop = threading.Event()   # before the bind: a port in use calls server_close() from inside __init__
        self.history = None
        super().__init__(addr, handler)
        self.moment = moment
        self.awaiting = awaiting
        self.halted = halted
        self.scenario = scenario
        self.request_timeout = request_timeout
        self.replay_interval = replay_interval
        self.ping_interval = ping_interval
        self.sample = load_sample(awaiting)  # never modified; handled state lives in self.handled
        if moment == "history":
            self.sample = at_history_moment(self.sample)
        elif moment == "health":
            self.sample = moved(self.sample, datetime.datetime.fromisoformat(HEALTH_MOMENT), usage=True)
        self.health = load_health()
        self._efficiency = None
        self._routes = None
        self.errors = []
        self.handled_enabled = handled_enabled
        self.lock = threading.Lock()
        self.handled = {}   # message id -> {"handled": bool, "handled_at": str|None}, in memory only
        self.extra = {}     # replay-created messages the server has seen (msg-0419), so they can be marked too
        self.subscribers = []
        self.clock = Replay(self.sample)  # handled_at = sample.now + seconds since the server started
        self.history, self.history_sample = load_sample_history(self.sample, week=history_week, owed=awaiting)

    def efficiency(self):
        with self.lock:
            if self._efficiency is None:
                self._efficiency = sample_efficiency(self.sample)
            return self._efficiency

    def routes_doc(self, query):
        """GET /api/routes from the SYNTHETIC sample mail folder (sample_routes): the collector's own document."""
        with self.lock:
            if self._routes is None:
                self._routes = sample_routes(self.sample)
        return self._routes.doc(query)

    def efficiency_doc(self, query):
        """GET /api/efficiency from the SYNTHETIC sample ledger (sample_efficiency): the collector's own document, with
        v17.11's (K8) wake-ups and its tenfold day laid over."""
        code, doc = self.efficiency().doc(query)
        return code, (v17_11_efficiency(doc) if code == 200 else doc)

    def history_doc(self, query):
        """GET /api/history from the in-memory sample history: the collector's own query code. from=all starts at the
        first record kept, and the document carries the timeline, as collector.py's."""
        if "from=all" in (query or ""):
            first = self.history.earliest()
            start = first if first is not None else datetime.datetime.fromisoformat(self.sample["now"]).timestamp() - 7 * 86400.0
            offset = datetime.datetime.fromisoformat(self.sample["now"]).utcoffset()
            iso = datetime.datetime.fromtimestamp(start, datetime.timezone(offset)).isoformat()
            query = query.replace("from=all", "from=" + quote(iso))
        try:
            doc = self.history.query(*history_store.parse_request(query))
        except ValueError as e:
            return 400, {"error": str(e)}
        u = self.sample["usage"]
        doc["now"] = self.clock.now_iso()
        doc["week"] = {"start": u["week_start"], "reset_at": u["reset_at"], "target_pct": u["target_pct"]}
        doc["timeline"] = self.efficiency().timeline()
        return 200, doc

    def health_doc(self, query):
        """GET /api/health from the mail health sample (always the same sample, whatever the moment)."""
        try:
            doc = health_source.select(self.health, query)
        except ValueError as e:
            return 400, {"error": str(e)}
        if self.halted:           # V20 (H5): the halt, and what it raised held, as Health's own rule holds them
            doc = copy.deepcopy(doc)
            now = doc.get("now") or HEALTH_NOW
            doc["halt"] = halt_block(now)
            doc["watch"] = halt_watch(now)
            health_source.hold_doc(doc, health_source.holder_of(sample_halt(now),
                                                                datetime.datetime.fromisoformat(now).timestamp()))
        return 200, doc

    def snapshot_bytes(self):
        """The sample file byte for byte (plus the factory block, with_factory) until a message has been marked; then
        the same JSON with those messages updated. The file on disk is never written."""
        with self.lock:
            marks = dict(self.handled)
        if not marks and self.moment == "snapshot" and not self.awaiting and not self.halted:
            with open(SNAPSHOT, "rb") as f:
                return with_factory(f.read(), reply=self.handled_enabled)
        snap = copy.deepcopy(self.sample)
        snap["factory"] = sample_site().block()
        snap["mail_edges"] = sample_mail_edges(snap["now"])
        if self.handled_enabled:          # v17.1 (K5): the Reply box shows under the same switch as Handled
            snap["reply"] = dict(REPLY_BLOCK)
        for m in snap["mail"]:
            if m["id"] in marks:
                m.update(marks[m["id"]])
        if self.halted:
            snap["halt"] = halt_block(snap["now"])
        return json.dumps(snap, ensure_ascii=False, indent=2).encode("utf-8")

    def _find(self, msg_id):
        for m in self.sample["mail"]:
            if m["id"] == msg_id:
                return m
        return self.extra.get(msg_id)

    def has_mail(self, msg_id):
        with self.lock:
            return self._find(msg_id) is not None

    def set_handled(self, msg_id, handled):
        """Update one message in memory and broadcast it as a `mail` event. Returns the updated message."""
        with self.lock:
            msg = copy.deepcopy(self._find(msg_id))
            mark = {"handled": handled, "handled_at": self.clock.now_iso() if handled else None}
            msg.update(mark)
            if msg_id in self.extra:
                self.extra[msg_id].update(mark)
            else:
                self.handled[msg_id] = mark
            subs = list(self.subscribers)
        for q in subs:
            q.put(("mail", msg))
        return msg

    def register_mail(self, msg):
        """A mail event the replay is about to send. Remember it (so it can be marked) and keep any handled state
        already set on it, so the looping replay does not un-handle it."""
        with self.lock:
            old = self.extra.get(msg["id"])
            if old is not None:
                msg = dict(msg, handled=old["handled"], handled_at=old["handled_at"])
            self.extra[msg["id"]] = copy.deepcopy(msg)
            return msg

    def subscribe(self):
        q = queue.Queue()
        with self.lock:
            self.subscribers.append(q)
        return q

    def unsubscribe(self, q):
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)

    def server_close(self):
        self.stop.set()
        super().server_close()
        if self.history is not None:
            try:
                self.history.close()
            except Exception:
                pass

    def handle_error(self, request, client_address):
        self.errors.append(sys.exc_info()[1])
        super().handle_error(request, client_address)


MOMENTS = ("snapshot", "history", "health")


def make_server(port=8765, replay_interval=REPLAY_INTERVAL, ping_interval=PING_INTERVAL, handled_enabled=False,
                request_timeout=REQUEST_TIMEOUT, scenario=None, moment="snapshot", history_week=False,
                awaiting=False, halted=False):
    if scenario is not None and scenario not in SCENARIOS:
        raise ValueError("unknown scenario %r" % (scenario,))
    if moment not in MOMENTS:
        raise ValueError("unknown moment %r" % (moment,))
    return Server((HOST, port), Handler, replay_interval, ping_interval, handled_enabled, request_timeout, scenario,
                  moment, history_week, awaiting, halted)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--replay-interval", type=float, default=REPLAY_INTERVAL, metavar="SECONDS",
                    help="seconds between scripted /events (default %(default)s)")
    ap.add_argument("--enable-handled", action="store_true",
                    help="turn on POST /api/mail/{id}/handled (in memory only; off by default)")
    ap.add_argument("--scenario", choices=SCENARIOS, default=None,
                    help="play a scripted scenario through the real collector Fleet instead of the default replay")
    ap.add_argument("--moment", choices=MOMENTS, default="snapshot",
                    help="serve the snapshot as it is (default), moved to the history sample's moment (Sun 11 Oct 19:18:04) or "
                         "to the mail health sample's (Mon 12 Oct 12:00:00)")
    ap.add_argument("--awaiting", action="store_true",
                    help="serve the item 7 sample (letters awaiting a reply; with --moment history, its owed spans too)")
    ap.add_argument("--halted", action="store_true",
                    help="serve a halted factory (V20, H5): the halt on the snapshot and on Health, SYNTHETIC")
    ap.add_argument("--lists", action="store_true",
                    help="serve the board's record with its open phase on two lists (v22.3)")
    ap.add_argument("--history-week", action="store_true",
                    help="extend the 24-hour sample history back over 8 days with SYNTHETIC repeats (7 d / This week)")
    ap.add_argument("--waiting-stale-days", type=float, default=7, metavar="DAYS",
                    help="the waiting graph hides an edge older than this (monitor.waiting_stale_days, default 7); with "
                         "--awaiting, a fraction of a day shows the toggle on the sample's hour-old letters")
    args = ap.parse_args(argv)
    global WAITING_STALE_DAYS, WITH_LISTS
    WITH_LISTS = args.lists
    if not args.waiting_stale_days > 0:
        ap.error("--waiting-stale-days must be greater than 0")
    WAITING_STALE_DAYS = args.waiting_stale_days
    factory_site.use(sample_site())    # the collector code it runs (Fleet, history, health) names things as the samples do
    if not args.replay_interval > 0:
        ap.error("--replay-interval must be greater than 0")
    extra = {"scenario": args.scenario} if args.scenario else {}
    if args.moment != "snapshot":
        extra["moment"] = args.moment
    if args.history_week:
        extra["history_week"] = True
    if args.awaiting:
        extra["awaiting"] = True
    if args.halted:
        extra["halted"] = True
    srv = make_server(args.port, args.replay_interval, handled_enabled=args.enable_handled, **extra)
    print("serving on http://localhost:%d (bound %s), replay every %gs, handled POST %s"
          % (srv.server_address[1], HOST, args.replay_interval, "ENABLED (memory only)" if args.enable_handled else "disabled"),
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
