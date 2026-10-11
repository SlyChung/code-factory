#!/usr/bin/env python3
"""Dev server for the fleet monitor front end (WO-57 steps 2 and 4).

Serves static/ at / and /static/..., GET /api/snapshot returns
design/fleet-monitor-handoff/sample-snapshot.json untouched, and GET /events is a FAKE SSE source that replays a
scripted, deterministic sequence of SPEC 3.5 events built from that sample. Binds 127.0.0.1 only.
Read-only: writes no file. No POST route until a later step.

    python3 tools/serve_sample.py [--port 8765] [--replay-interval 3]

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
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
STATIC = os.path.join(ROOT, "static")
SNAPSHOT = os.path.join(ROOT, "design", "fleet-monitor-handoff", "sample-snapshot.json")
HOST = "127.0.0.1"

REPLAY_INTERVAL = 3.0  # seconds between scripted events, and the quiet time before the first (--replay-interval)
PING_INTERVAL = 15.0   # seconds between ": ping" comment lines (SPEC 3.5)
NEW_SUBAGENT_ID = "pipelines/label_threads"  # the subagent that appears and is later removed (not in the sample)
NEW_MAIL_ID = "msg-0419"                      # the message that arrives (not in the sample); re-sent each loop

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

def load_sample():
    with open(SNAPSHOT, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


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
        a = touched(get("pipelines/gmail_ingest"), now, tool="Read")
        a["history"]["tool_calls"].append(now)
        return [("tool_call", {"id": a["id"], "t": now, "tool": "Read"}), ("agent", a)]

    def task_done(now):
        a = get("pipelines/attachment_store")
        a["task"]["done"] += 1
        return [("agent", touched(a, now))]

    def context_crosses_70(now):
        return [("agent", touched(get("pipelines"), now, context_pct=72))]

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
        a = get("pipelines/gmail_ingest")
        a.update({"id": NEW_SUBAGENT_ID, "name": "label_threads", "parent": "pipelines", "kind": "subagent",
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
    server_version = "FleetSample/4"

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
        next_step_at = t0 + interval
        next_ping_at = t0 + ping_every
        i = 0
        try:
            while not srv.stop.is_set():
                due = min(next_step_at, next_ping_at)
                if srv.stop.wait(max(0.0, due - time.monotonic())):
                    break
                now = time.monotonic()
                out = []
                if now >= next_ping_at:
                    out.append(": ping\n\n")
                    next_ping_at += ping_every
                if now >= next_step_at:
                    for event, data in steps[i % len(steps)](replay.now_iso()):
                        out.append(frame(event, data))
                    i += 1
                    next_step_at += interval
                if out:
                    self.wfile.write("".join(out).encode("utf-8"))
                    self.wfile.flush()
        except OSError:
            pass  # the client went away (broken pipe, reset): that is the normal end of a stream

    def _handle(self, head):
        raw = urlsplit(self.path).path
        if "%2f" in raw.lower() or "%5c" in raw.lower() or "%00" in raw:
            return self._send(400, b"bad path\n", "text/plain; charset=utf-8", head)
        path = unquote(raw)
        if path == "/api/snapshot":
            with open(SNAPSHOT, "rb") as f:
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

    do_POST = do_PUT = do_DELETE = do_PATCH = _no

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


class Server(ThreadingHTTPServer):
    """Carries the replay settings; server_close() also ends any open /events streams. Handler errors that
    escape are collected in .errors (and still printed) so a test can assert there were none."""

    daemon_threads = True

    def __init__(self, addr, handler, replay_interval, ping_interval):
        super().__init__(addr, handler)
        self.replay_interval = replay_interval
        self.ping_interval = ping_interval
        self.sample = load_sample()
        self.stop = threading.Event()
        self.errors = []

    def server_close(self):
        self.stop.set()
        super().server_close()

    def handle_error(self, request, client_address):
        self.errors.append(sys.exc_info()[1])
        super().handle_error(request, client_address)


def make_server(port=8765, replay_interval=REPLAY_INTERVAL, ping_interval=PING_INTERVAL):
    return Server((HOST, port), Handler, replay_interval, ping_interval)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--replay-interval", type=float, default=REPLAY_INTERVAL, metavar="SECONDS",
                    help="seconds between scripted /events (default %(default)s)")
    args = ap.parse_args(argv)
    if not args.replay_interval > 0:
        ap.error("--replay-interval must be greater than 0")
    srv = make_server(args.port, args.replay_interval)
    print("serving on http://localhost:%d (bound %s), replay every %gs" % (srv.server_address[1], HOST, args.replay_interval),
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
