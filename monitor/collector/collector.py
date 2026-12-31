#!/usr/bin/env python3
"""Fleet monitor collector: the real server behind the page in static/.

    python3 collector/collector.py [--config FACTORY_TOML] [--port N] [--meter PATH] [--status-cmd CMD] [--socket PATH] ...

Every default comes from the factory's factory.toml ([monitor], [gate], [owner], [agents.*], [layout]), read through
the kit's hooks/factory_config.py: --config, else $FACTORY_TOML, else factory.toml beside the kit. Flags override it.

Binds monitor.bind, 127.0.0.1 by default. GET only (plus POST /api/mail/{id}/handled and, v17.1, /api/mail/{id}/reply, both under
monitor.handled; a reply is filed with the kit's own writer, bin/letterfile.py). Writes nothing but its
own Unix socket file, the history database (--history-db, metadata only, mode 0600, outside the repository; off with
--no-history) and, if --series-file is given, that file. Standard library only. See collector/README.md.

/api/* and /events need the login cookie: the token is made at start, printed once on stdout and kept in memory.
"""
import argparse
import datetime
import hmac
import json
import math
import mimetypes
import os
import queue
import re
import secrets
import shlex
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mail_source       # noqa: E402
import agent_ingest      # noqa: E402
import datastack_source  # noqa: E402
import board_source      # noqa: E402
import lane_line         # noqa: E402
import efficiency_source  # noqa: E402
import places_source      # noqa: E402
import work_source        # noqa: E402
import kept               # noqa: E402  (v21, K8)
import base_export       # noqa: E402
import health_source     # noqa: E402
import halt_source       # noqa: E402  (V20, H5: the owner's halt, read from its record on disk)
import routes_source     # noqa: E402
import efficiency        # noqa: E402
import history_store     # noqa: E402
import compactions       # noqa: E402  (v17.9, K1)
import letters_source    # noqa: E402
import mailnames         # noqa: E402
import figures           # noqa: E402  (v18.7, K3: the figures file for the MCP server's tools)
import devices as devices_mod  # noqa: E402
import front_door as front_door_mod  # noqa: E402  (v21.1, K1)
import usage_source      # noqa: E402
import factory_site as site  # noqa: E402

REPO = os.path.realpath(os.path.join(HERE, ".."))
DEFAULT_STATIC = os.path.join(REPO, "static")
HOST = "127.0.0.1"
PING_INTERVAL = 15.0
POLL_INTERVAL = 30.0
SUBSCRIBER_QUEUE = 1000
HANDLED_ROUTE = re.compile(r"^/api/mail/([^/]+)/handled$")
REPLY_ROUTE = re.compile(r"^/api/mail/([^/]+)/reply$")       # v17.1 (K5)
REPLY_MAX_CHARS = 8000                                        # monitor.reply_max_chars
DEVICE_ROUTE = re.compile(r"^/api/devices/([0-9a-f]{12})/(revoke|lifetime)$")     # v16.4
COOKIE_NAME = "factory_monitor"   # main() sets monitor.cookie_name
LOGIN_MAX_BODY = 1024
REQUEST_TIMEOUT = 10.0   # seconds a client may stall while sending a request (line, headers or body); not applied to /events

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


def frame(event, data):
    """One SSE message: `event:` and a single-line `data:` (compact JSON), ended by a blank line."""
    return "event: %s\ndata: %s\n\n" % (event, json.dumps(data, separators=(",", ":"), ensure_ascii=False))


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def token_matches(given, real):
    """Constant-time comparison on UTF-8 bytes. Anything that is not a str, or cannot be encoded, does not match."""
    if not isinstance(given, str) or not isinstance(real, str) or not real:
        return False
    return hmac.compare_digest(given.encode("utf-8", "replace"), real.encode("utf-8"))


def cookie_values(headers, name):
    """v21.1 (K2): the values of every cookie called `name` in the Cookie headers, in order. Split by hand: the standard
    library's SimpleCookie stops at the first cookie it cannot parse (a quote, a space or a backslash in another app's
    value on the same host) and drops every cookie after it, the monitor's own included."""
    out = []
    for header in headers:
        for part in str(header).split(";"):
            key, eq, value = part.strip().partition("=")
            if eq and key.strip() == name:
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] == '"':
                    value = value[1:-1]
                if value:
                    out.append(value)
    return out


def announce_login(port, token, out=None):
    """The only place the token is ever shown: one line on stdout, flushed. Not a log line, not a file."""
    out = sys.stdout if out is None else out
    out.write("open http://localhost:%d/login#%s\n" % (port, token))
    out.flush()


class Subscriber:
    def __init__(self):
        self.q = queue.Queue(SUBSCRIBER_QUEUE)
        self.lost = False   # set when the queue overflowed: the stream is closed so the page re-syncs by snapshot


class App:
    """The collector's state and sources. No networking here except through the injected pieces."""

    def __init__(self, meter_path, threshold_path=None, status_argv=None, series_file=None, static_dir=DEFAULT_STATIC,
                 handled_enabled=False, clock=time.time, mono=time.monotonic, data_stack_cache=datastack_source.CACHE_SECONDS,
                 mail_dir=None, token=None, history=None, letters_dir=None, awaiting_mailboxes=None, health_dir=None, vault_dir=None,
                 threshold=None, status_cwd=None, board=None, kit_status=None, efficiency=None, citations=None,
                 devices_path=None, public_host=None, public_port=443, device_days=90, reply_poke=None, reply_max_chars=REPLY_MAX_CHARS,
                 presence=None, actions_log=None, front_door=None, answers=None, mailboxes=None):
        # The login token lives in this object only. A restart builds a new App and so a new token.
        self.token = token or secrets.token_urlsafe(32)
        self.clock = clock
        self._lanes = {}      # v16.6 (K2): {agent id: what its lane says it is on}; first, as the Fleet emits while built
        # v16.4: the remembered devices (<tools_dir>/monitor/devices.json; None: in memory only), the one more host the
        # collector answers (monitor.public_host, through Tailscale Serve; None: localhost only, as before), and a new
        # device's default lifetime (monitor.device_days)
        self.devices = devices_mod.Devices(devices_path, clock=clock)
        self.public_host = (public_host or "").strip().lower() or None
        # V20 addendum (package 20, K1): the HTTPS port Tailscale Serve answers on for it (monitor.public_port; 443: the
        # bare name and :443, as before; any other: only <public_host>:<public_port>)
        self.public_port = int(public_port)
        self.device_days = devices_mod.lifetime(device_days)
        # v21.1 (K1): the owner's sign-in proxy, trusted by its secret and a listed user (None: none, as before)
        self.front_door = front_door
        self.static = os.path.realpath(static_dir)
        self.handled_enabled = handled_enabled
        # v17.1 (K5): the Reply box, under the same switch as Handled: its body's cap (monitor.reply_max_chars) and the
        # poke (bin/fleetagent.poke, given by main(); None: the poke is owed and the answer says so)
        self.reply_poke = reply_poke
        self.reply_max_chars = int(reply_max_chars)
        # v18.4 (K6-K8): "I'm here" and the poke, the dashboard's only actions on the factory (bin/presence.py through
        # presence_of(); None: both answer 503), and the log of each one done: {t, device, action}
        self.presence = presence
        self.mailboxes = mailboxes    # v2.0.0 (part 5, K5): () -> the factory's own mailboxes; None: any folder there
        self.answers = answers        # v2.0.0 (part 5, K3): Answers(config), or None: both routes answer 503
        self.actions_log = actions_log
        self.usage_src = usage_source.UsageSource(meter_path, threshold_path, series_file, clock=clock, history=history,
                                                  threshold=threshold)
        self.data_src = datastack_source.DataStackSource(status_argv or [], clock=mono, cache_seconds=data_stack_cache,
                                                         cwd=status_cwd)
        # history: a history_store.HistoryStore (or None). It sees every fleet event before the page does.
        self.history = history
        self.fleet = agent_ingest.Fleet(self._fleet_event, self.iso, clock=clock)
        if history is not None:
            history.prime(self.fleet.agents())
        self.lock = threading.Lock()
        self.subscribers = []
        self.stop = threading.Event()
        self._sent = {"alarm": "null"}     # event name -> last JSON broadcast by poll_once (v17.3: no alarm to start)
        self._sent["halt"] = json.dumps(self.halt(), ensure_ascii=False)   # V20 (H5): the snapshot carries the first
        self.failing = {}   # v15.1: a polled part that keeps failing -> {since, error}, its first failure and its type
        self.mail, self._vault = None, vault_dir
        if mail_dir:
            self.mail = mail_source.MailSource(mail_dir, self.usage_src.tz)
            self.mail.refresh()     # the initial load: in the snapshot, no events
        # Item 7: letters awaiting a reply, from the header lines of the letters under letters_dir (the correspondence
        # root). None = off: no `awaiting`, every message's `asks` is false, no sources.letters.
        self.letters = None
        self._asks = set()          # Mail ids of the letters in the owner's mailbox that are owed a reply
        if letters_dir:
            self.letters = letters_source.LettersSource(letters_dir, self.usage_src.tz, mailboxes=awaiting_mailboxes,
                                                        clock=clock, vault=vault_dir)   # v17.1 (K4): closed tasks
            self.poll_letters()     # the initial scan: in the snapshot (the events it sends go to nobody yet)
        # Mail health: counts from the letters' names and sizes under health_dir (the correspondence root), the upgrades
        # and old names from vault_dir. None = off: GET /api/health answers 503.
        self.health = None
        if health_dir:
            self.health = health_source.HealthSource(health_dir, self.usage_src.tz, vault=vault_dir, store=history,
                                                     clock=clock, kit_status=kit_status, failing=self.failing_sources,
                                                     citations=citations, sessions=health_source.agent_sessions)
            self.poll_health()      # the first compute, so /api/health answers from the start
        # v15.4: who writes to whom, by release, from the same letters' names (GET /api/routes)
        self.routes = routes_source.RoutesSource(health_dir, self.usage_src.tz, vault=vault_dir, clock=clock) \
            if health_dir else None
        # The board and the roadmap (v11): a board_source.BoardSource, given the letters' verdicts and loops and the
        # fleet's agents. None = off: GET /api/board and /api/roadmap answer 503.
        self.board = board
        self._board_sent = None          # v16.6: the snapshot the last `board` event carried
        if board is not None:
            board.inputs = self._board_inputs
        # v15: the Efficiency screen (efficiency_source.EfficiencySource), or None: GET /api/efficiency answers 503
        self.efficiency = efficiency
        # v19.5 (K1): the board's record as one document of work (work_source.WorkSource), or None: GET /api/work 503
        self.work = None
        self.places = None      # v21.7: every place now and its history (places_source.PlacesSource): GET /api/places

    def _fleet_event(self, event, data):
        if self.history is not None:
            self.history.observe(event, data)
        if event == "agent" and isinstance(data, dict):
            data = self._with_line(data)
        self.broadcast(event, data)

    def _with_line(self, a):
        """v16.6 (K2): the agent object with its lane's line (`on`), when there is one."""
        with self.lock:
            line = self._lanes.get(a.get("id"))
        return dict(a, on=dict(line)) if line is not None else a

    def agents(self):
        """The fleet's agents, each with its lane's line (v16.6)."""
        return [self._with_line(a) for a in self.fleet.agents()]

    def lane_lines(self):
        """v16.6 (K2): {agent id: line} from what the collector already reads: the Efficiency source's spans and work
        packages, the board's tasks and run queue, the letters scan, the ledger's last hours and the conformance notes."""
        rec = getattr(self.efficiency, "records", None) or {}       # a part without records (a test's stand-in): none
        tasks, waiting, vault = {}, [], None
        if self.board is not None and hasattr(self.board, "tasks"):
            tasks = self.board.tasks()
            code, doc = self.board.board_doc()
            waiting = doc.get("queue") or [] if code == 200 else []
            vault = self.board.vault
        last = self.letters.last if self.letters is not None and self.letters.status().get("ok") else None
        now = self.clock()
        ledger = self.history.ledger_rows(now - lane_line.LEDGER_SECONDS) if self.history is not None else []
        config = getattr(self.board, "config", None)
        fresh = (lane_line.fresh_of(config.at_root(os.path.join(config.layout["tools_dir"], "watch", "fresh.jsonl")))
                 if config is not None else {})      # v16.7 (K3): the watcher's own log, read, never written
        return lane_line.build(self.fleet.agents(), active=rec.get("active") or {}, tasks=tasks, roster=site.SITE.types, fresh=fresh,
                               work_packages=rec.get("letters") or [], inbox=lane_line.inbox_of((last or {}).get("verdicts")),
                               waiting=waiting, ledger=ledger, conformance=lane_line.conformance_times(vault), now=now,
                               iso=self.iso)

    def poll_lanes(self):
        """v16.6 (K2): rebuild the lanes' lines; an `agent` event for each agent whose line changed."""
        lines = self.lane_lines()
        with self.lock:
            changed = {i for i, line in lines.items() if self._lanes.get(i) != line}
            self._lanes = {i: dict(line) for i, line in lines.items()}
        if changed:
            for a in self.fleet.agents():
                if a.get("id") in changed:
                    self.broadcast("agent", self._with_line(a))

    def history_loop(self, interval=history_store.TICK):
        with said_if_it_ends("history"):
            while not self.stop.wait(interval):
                try:
                    self.history.tick()
                    self.history.keep_failing(self.failing_sources())    # v21.4 (K3)
                except Exception as e:     # the type only
                    sys.stderr.write("history tick failed: %s\n" % type(e).__name__)

    def board_loop(self, interval=board_source.CACHE_SECONDS):
        """The board's own thread (review of #2): a slow vault never holds up the poll that feeds every other screen.
        Each pass rebuilds the documents when they are older than the cache and keeps the day's goal counts."""
        with said_if_it_ends("board"):
            while not self.stop.wait(interval):
                try:
                    self.poll_board()
                except Exception as e:     # the type only: never a note's name or content
                    sys.stderr.write("board failed: %s\n" % type(e).__name__)

    def history_doc(self, query):
        """GET /api/history?from=ISO&to=ISO&bin=N. -> (status, body). v15 (K9): from=all starts at the first record kept;
        the document carries the timeline when the Efficiency source is on."""
        if self.history is None:
            return 503, {"error": "history is off"}
        if "from=all" in (query or ""):
            first = self.history.earliest()
            start = first if first is not None else self.clock() - 7 * 86400.0
            query = query.replace("from=all", "from=" + quote(self.iso(start)))
        try:
            doc = self.history.query(*history_store.parse_request(query))
        except ValueError as e:
            return 400, {"error": str(e)}
        usage, _ = self.usage_src.poll(live=self.fleet.seven_day())
        doc["now"] = self.iso(self.clock())
        doc["week"] = None if usage is None else {"start": usage["week_start"], "reset_at": usage["reset_at"],
                                                  "target_pct": usage["target_pct"]}
        if self.efficiency is not None:
            try:
                doc["timeline"] = self.efficiency.timeline()
            except Exception:
                doc["timeline"] = None
        return 200, doc

    def poll_health(self):
        """Mail health: the open items in the owner's mailbox every pass, the full recompute nightly (and once at start)."""
        if self.health is not None:
            self.health.poll()

    def _board_inputs(self):
        last = self.letters.last if self.letters is not None and self.letters.status().get("ok") else None
        return ((last or {}).get("verdicts", {}), (last or {}).get("loops", []), self.fleet.agents())

    def poll_board(self):
        """The board, then the Efficiency source (v15: the records the ledger's task and rework come from), each on its
        own: one's failure never stops the other, and is logged under its own name, by type only (v15.1)."""
        for name, part in (("board", self.board), ("work", getattr(self, "work", None)),     # v21 (K8): work too
                           ("places", getattr(self, "places", None)),                    # v21.7
                           ("efficiency", self.efficiency)):
            if part is None:
                continue
            try:
                part.poll()
                if name == "board":
                    self._board_changed()
            except Exception as e:     # the type only: never a note's name or content
                sys.stderr.write("%s failed: %s\n" % (name, type(e).__name__))
                with self.lock:
                    was = self.failing.get(name)
                    self.failing[name] = {"since": was["since"] if was else self.clock(), "error": type(e).__name__}
            else:
                with self.lock:
                    self.failing.pop(name, None)
        first = getattr(self.efficiency, "first_under_way", None)
        if first is not None and first():
            return                            # v21.9: a request's first pass: no records yet to make the lines from
        try:
            self.poll_lanes()                 # v16.6 (K2): after the board and the Efficiency source it reads
        except Exception as e:                # the type only
            sys.stderr.write("lanes failed: %s\n" % type(e).__name__)

    def _board_changed(self):
        """v16.6 (K1): a `board` event when the documents' snapshot changed since the last one sent, so the Board and the
        Roadmap redraw from the same build."""
        stamp = self.board.snapshot() if hasattr(self.board, "snapshot") else None
        if stamp is not None and stamp != self._board_sent:
            self._board_sent = stamp
            self.broadcast("board", {"snapshot": stamp})

    def failing_sources(self):
        """v15.1: the polled parts failing now, for Health: [{source, since (ISO, its first failure), error (the type)}]."""
        with self.lock:
            failing = dict(self.failing)
        stuck = getattr(self.efficiency, "stuck", None)      # v21.9: a pass that does not end, the board's loop in it or not
        began = stuck() if stuck is not None else None
        if began is not None:
            failing["efficiency"] = {"since": failing.get("efficiency", {}).get("since", began), "error": "TimeoutError"}
        items = sorted(failing.items())
        return [{"source": n, "since": self.iso(f["since"]), "error": f["error"]} for n, f in items]

    def efficiency_doc(self, query):
        """GET /api/efficiency (v15). -> (status, body)."""
        if self.efficiency is None:
            return 503, {"error": "efficiency is off"}
        return self.efficiency.doc(query)

    def week_start(self):
        usage, _ = self.usage_src.poll(live=self.fleet.seven_day())
        t = history_store._ts(usage.get("week_start")) if usage else None
        return t

    def board_doc(self, which):
        """GET /api/board or /api/roadmap. -> (status, body)."""
        if self.board is None:
            return 503, {"error": "the board is off"}
        if which == "board":
            return self.board.board_doc()
        code, doc = self.board.roadmap_doc()
        if code == 200 and self.efficiency is not None:     # v15 (K7): what each phase will cost
            try:
                costs = self.efficiency.estimates(doc.get("goals") or [])
            except Exception:
                costs = {}
            doc = dict(doc, goals=[dict(g, estimate=costs[g["id"]]) if g.get("id") in costs else g for g in doc.get("goals") or []])
        return code, doc

    def answers_doc(self):
        """GET /api/answers (v2.0.0, part 5, K3): what waits for the owner's answer. -> (status, body)."""
        if self.answers is None:
            return 503, {"error": "not available"}
        try:
            rows = self.answers.waiting()
        except Exception as e:
            return 503, {"error": "the questions could not be read (%s)" % type(e).__name__}
        return 200, {"now": self.clock(), "enabled": bool(self.handled_enabled), "max_chars": self.answers.max_chars, "items": rows}

    def work_doc(self):
        """GET /api/work (v19.5, K1). -> (status, body)."""
        if self.work is None:
            return 503, {"error": "the board is off"}
        return self.work.doc()

    def places_doc(self):
        """GET /api/places (v21.7). -> (status, body)."""
        if self.places is None:
            return 503, {"error": "the board is off"}
        return self.places.doc()

    def design_doc(self):
        """GET /api/design (v17.2, K3). -> (status, body)."""
        if self.board is None:
            return 503, {"error": "the board is off"}
        return self.board.design_doc()

    def run_doc(self, rid):
        """GET /api/runs/<id> (W4). -> (status, body)."""
        if self.board is None:
            return 503, {"error": "the board is off"}
        return self.board.run_doc(rid)

    def routes_doc(self, query):
        """GET /api/routes?period=<release>|current (v15.4). -> (status, body)."""
        if getattr(self, "routes", None) is None:
            return 503, {"error": "mail health is off"}
        return self.routes.doc(query)

    def health_doc(self, query):
        """GET /api/health[?from=YYYY-MM-DD&to=YYYY-MM-DD]. -> (status, body)."""
        if self.health is None:
            return 503, {"error": "mail health is off"}
        code, doc = self.health.document(query)
        if code == 200:                        # v16.7 (K2): requests the plugin saw with no usage, per agent per day
            try:
                doc["calls_without_tokens"] = (self.history.calls_without_tokens(self.health.tz)
                                               if self.history is not None else [])
            except Exception:
                doc["calls_without_tokens"] = []
            # v17.8 (K1): the meter says when it cannot count: each agent's lines the plugin could not send (its
            # session's count), and each session whose usage stopped arriving while its tool calls went on
            doc["meter_dropped"] = [{"agent": a["id"], "n": a["dropped"]} for a in self.fleet.agents() if a.get("dropped")]
            try:
                doc["not_counted"] = self.history.not_counted(self.health.tz) if self.history is not None else []
            except Exception:
                doc["not_counted"] = []
            # v19.2 (A6): the readings the ledger did not add (a dip in one session, a minute past the bound)
            try:
                doc["ledger_anomalies"] = self.history.anomalies(self.health.tz) if self.history is not None else []
            except Exception:
                doc["ledger_anomalies"] = []
            # v17.9 (K1, K2): compactions per agent per day, marked, beside the fresh starts; each agent's idle
            # compaction as its settings render it
            try:
                watch = os.path.dirname(site.SITE.pokes) if site.SITE.pokes else None
                recs = compactions.read(os.path.join(watch, "compactions.jsonl")) if watch else []
                fresh = compactions.read_fresh(os.path.join(watch, "fresh.jsonl")) if watch else []
                doc["compactions"] = compactions.days(self.history, recs, fresh, self.health.tz, self.clock())
            except Exception:
                doc["compactions"] = []
            try:
                doc["idle_compaction"] = compactions.idle_settings(getattr(site.SITE, "settings", {}) or {})
            except Exception:
                doc["idle_compaction"] = []
        return code, doc

    def _asking(self, msg, known=None):
        about = mailnames.about(msg["id"] + ".md", known or health_source.names_now(self._vault)) or {}
        return dict(msg, asks=msg["id"] in self._asks and not msg.get("handled"), task=about.get("task") or about.get("goal"))

    def messages(self):
        if self.mail is None:
            return []
        known = health_source.names_now(self._vault)             # once for them all: each asking looks at every file of the board
        return [self._asking(m, known) for m in self.mail.messages()]

    def poll_mail(self):
        """Rescan the mail directories; one `mail` event per new or changed message. Logs nothing about letters."""
        if self.mail is not None:
            for msg in self.mail.refresh():
                self.broadcast("mail", self._asking(msg))

    def poll_letters(self):
        """Item 7: rescan the letters (headers only). An `agent` event for each agent whose `awaiting` changed, a `mail`
        event for each listed message whose `asks` changed, and the owed spans to the history. A failed scan clears
        every `awaiting` (the page then shows none) and leaves the history's spans as they were."""
        if self.letters is None:
            return
        res = self.letters.scan()
        ok = self.letters.status()["ok"]
        self.fleet.set_awaiting(res["fleet"] if ok else {})
        edges = res.get("mail_edges", []) if ok else []          # v17.5 (K3): the mail graph's links, when they change
        if edges != getattr(self, "_mail_edges", None):
            self._mail_edges = edges
            self.broadcast("mail_edges", {"mail_edges": edges})
        asks = letters_source.owed_mail_ids(res) if ok else set()
        flipped, self._asks = asks ^ self._asks, asks
        if flipped and self.mail is not None:
            for msg in self.mail.messages():
                if msg["id"] in flipped:
                    self.broadcast("mail", self._asking(msg))
        if ok and self.history is not None:
            self.history.record_owed({(agent, r["to"]): history_store._ts(r["since"])
                                      for agent, rows in res["fleet"].items() for r in rows})

    def mail_loop(self, interval=mail_source.POLL_INTERVAL):
        with said_if_it_ends("mail"):
            self._mail_loop(interval)

    def _mail_loop(self, interval):
        while not self.stop.wait(interval):
            try:
                self.poll_mail()
            except Exception as e:     # the type only: never a message that could quote a letter
                sys.stderr.write("mail poll failed: %s\n" % type(e).__name__)

    def iso(self, ts):
        return self.usage_src.iso(ts)

    # -------------------------------------------------------------- SSE
    def subscribe(self):
        s = Subscriber()
        with self.lock:
            self.subscribers.append(s)
        return s

    def unsubscribe(self, s):
        with self.lock:
            if s in self.subscribers:
                self.subscribers.remove(s)

    def broadcast(self, event, data):
        item = (event, data)
        with self.lock:
            subs = list(self.subscribers)
        for s in subs:
            try:
                s.q.put_nowait(item)
            except queue.Full:
                s.lost = True

    def reply_block(self):
        """v17.1 (K5): what the Mail view's Reply box needs: on (the Handled switch, and a mailbox to reply from), its
        cap, the protocol's five openings and the default one."""
        lf = letterfile()
        return {"enabled": bool(self.handled_enabled and self.mail is not None), "max_chars": self.reply_max_chars,
                "openings": list(lf.OPENINGS), "default": "awareness, no action"}

    def answer(self, kind, nid, text, since=None):
        """v2.0.0 (part 5, K3): the owner's answer to one open question. -> (status, answer). A letter it files is poked as
        a reply is; the answer stands whatever the poke does."""
        try:
            out = self.answers.give(kind, nid, text, self.clock(), since)
        except self.answers.Refused as why:
            return 409, {"error": str(why)}
        if out.get("file"):
            box, _ = out["file"].split("/", 1)
            try:
                if self.answers.gate_is_shut():          # nothing starts a turn past the gate: the watcher tells the vault
                    out["poke"] = "poke owed: the usage gate is shut; the watcher pokes about waiting mail once it opens"
                    return 200, out
                out["poke"] = (self.reply_poke(box, os.path.join(self.answers.mail, out["file"])) if self.reply_poke
                               else "poke owed: no poke configured")
            except Exception as e:
                out["poke"] = "failed: %s" % type(e).__name__
        return 200, out

    def reply(self, mid, body, asking, file_it):
        """v17.1 (K5): one reply from the owner to the sender of his letter <mid>: written, poked, and the original
        filed when asked, in that order. -> (status, answer). The original is never filed unless its reply is written."""
        lf = letterfile()
        msg = self.mail.message(mid) if self.mail is not None else None
        if msg is None:
            return 404, {"error": "unknown message id"}
        owner = site.SITE.owner
        sender = re.split(r",|\s*\(", (msg.get("from") or "").replace("`", "").replace("*", ""), 1)[0].strip().lower()
        sender = site.SITE.aliases.get(sender, sender)
        box = {s: m for s, _, m in site.SITE.outside}.get(sender, sender)
        root = os.path.dirname(self.mail.dir)
        if not re.fullmatch(r"[a-z0-9][a-z0-9_]*", box or "") or box == owner or os.path.islink(os.path.join(root, box)) \
                or not os.path.isdir(os.path.join(root, box)):
            return 409, {"error": "the sender has no mailbox to reply to", "step": "write"}
        if self.mailboxes is not None and box not in self.mailboxes():      # an old design session's: nothing reads it now
            return 409, {"error": "%s is outside the factory and reads no mail: tell it yourself" % box, "step": "write"}
        subject = msg.get("subject") or ""
        subject = subject if subject.lower().startswith("re:") else "Re: " + subject
        now = datetime.datetime.fromtimestamp(self.clock(), self.usage_src.tz)
        try:
            (_, name), = letterfile().write(root, owner, [box], subject, asking, body, now,
                                            in_reply_to="%s/%s.md" % (owner, mid))
        except lf.WriteError:
            return 409, {"error": "the reply could not be written; nothing was filed", "step": "write"}
        out = {"written": "%s/%s" % (box, name)}
        path = os.path.join(root, box, name)
        try:
            out["poke"] = self.reply_poke(sender, path) if self.reply_poke else "poke owed: no poke configured"
        except Exception as e:     # the reply stands: the poke is owed, and the answer says so
            out["poke"], out["failed"] = "failed: %s" % type(e).__name__, "poke"
        if file_it:
            with self.lock:
                moved = self.mail.mark_handled(mid)
            out["handled"] = moved
            if moved != "moved":
                out.setdefault("failed", "handled")
        else:
            out["handled"] = "left"
        self.poll_mail()
        return 200, out

    # -------------------------------------------------------------- state
    def snapshot(self):
        usage, usage_src = self.usage_src.poll(live=self.fleet.seven_day())
        data_stack, ds_src = self.data_src.get()
        sources = {"usage": usage_src, "data_stack": ds_src, "agents": self.fleet.status()}
        if self.mail is not None:
            sources["mail"] = self.mail.status()
        if self.letters is not None:
            sources["letters"] = self.letters.status()
        return {"now": self.iso(self.clock()), "factory": site.SITE.block(), "agents": self.agents(), "usage": usage,
                "mail": self.messages(), "reply": self.reply_block(), "mail_edges": self.mail_edges(),
                "data_stack": data_stack, "sources": sources, "alarm": self.alarm(), "halt": self.halt(),
                **self.here_block()}

    def halt(self):
        """V20 (H5): the owner's halt for every screen (halt_source.block), read from its record at each pass; a reader
        that fails is a halt whose start is unknown (fail closed). It is shown, and wakes nobody."""
        try:
            return halt_source.block(getattr(site.SITE, "halt", None), self.clock(), self.usage_src.tz,
                                     pokes=getattr(site.SITE, "pokes", None))
        except Exception:
            return {"halted": True, "since": None, "why": None, "now": False, "unknown": True, "spans": [], "days": {},
                    "interrupted": None, "working": None}

    def here_block(self):
        """v18.4 (K6): {"here": the window's state, its lengths and the agents} for every page; {} without presence."""
        if self.presence is None:
            return {}
        try:
            return {"here": dict(self.presence.state(), lengths=list(self.presence.lengths),
                                 agents=list(self.presence.agents))}
        except Exception as e:      # the type only; the page shows no window rather than failing
            sys.stderr.write("here failed: %s\n" % type(e).__name__)
            return {}

    def mail_edges(self):
        """v17.5 (K3): the mail graph's links from the last good scan; none without one."""
        last = self.letters.last if self.letters is not None and self.letters.status().get("ok") else None
        return list((last or {}).get("mail_edges") or [])

    def alarm(self):
        """v17.3 (A2): the watcher's open fleet alarm, the banner on every screen; None without one or without Health."""
        return self.health.alarm_now() if self.health is not None else None

    def poll_once(self):
        """Re-read the sources and broadcast `usage`, `data_stack`, `sources` for what changed since the last poll.
        The letters are rescanned first (item 7: every poll interval; letters move slowly)."""
        try:
            self.poll_letters()
        except Exception as e:     # the type only: never a message that could name a letter
            sys.stderr.write("letters scan failed: %s\n" % type(e).__name__)
        try:
            self.poll_health()
        except Exception as e:     # the type only, as for the letters
            sys.stderr.write("mail health failed: %s\n" % type(e).__name__)
        snap = self.snapshot()
        for name, value in (("usage", snap["usage"]), ("data_stack", snap["data_stack"]), ("sources", snap["sources"]),
                            ("alarm", snap["alarm"]), ("halt", snap["halt"])) + ((("here", snap["here"]),) if "here" in snap else ()):
            blob = json.dumps(value, ensure_ascii=False)
            if self._sent.get(name) != blob:
                self._sent[name] = blob
                self.broadcast(name, value)
        return snap

    def poll_loop(self, interval):
        with said_if_it_ends("poll"):
            while not self.stop.wait(interval):
                try:
                    self.poll_once()
                except Exception as e:  # a source bug must not stop the others
                    sys.stderr.write("poll failed: %s\n" % type(e).__name__)

    # -------------------------------------------------------------- static files
    def resolve_static(self, rel):
        """Map a URL-relative path to a file inside the static dir, or None. Refuses traversal and symlink escapes."""
        if "\x00" in rel or "\\" in rel:
            return None
        parts = [p for p in rel.split("/") if p != ""]
        if any(p in (".", "..") for p in parts):
            return None
        path = os.path.realpath(os.path.join(self.static, *parts))
        if path != self.static and not path.startswith(self.static + os.sep):
            return None
        return path if os.path.isfile(path) else None


class Handler(BaseHTTPRequestHandler):
    server_version = "FleetCollector/1"

    def setup(self):
        # Read timeout for the request socket (StreamRequestHandler.setup applies self.timeout). The /events stream
        # clears it (see _stream): that path only writes, and an idle gap there is normal.
        self.timeout = getattr(self.server, "request_timeout", REQUEST_TIMEOUT)
        super().setup()

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except TimeoutError:
            # A stalled client (mid-line, mid-headers or mid-body): just close. Nothing about it is logged.
            self.close_connection = True

    def _send(self, code, body, ctype):
        self.send_response(code)
        refresh = getattr(self, "_refresh", None)
        if refresh:                       # v16.4: a device that never expires has its cookie renewed on a visit
            self.send_header("Set-Cookie", refresh)
            self._refresh = None
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _text(self, code, text):
        self._send(code, (text + "\n").encode("utf-8"), "text/plain; charset=utf-8")

    def _json(self, code, obj):
        self._send(code, dumps(obj), "application/json; charset=utf-8")

    def _allowed_host(self):
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        return host in ("localhost:%d" % port, "127.0.0.1:%d" % port) or self._public()

    def _public(self):
        """v16.4: the request came through monitor.public_host (Tailscale Serve), with no port or :443. V20 addendum
        (package 20, K1): on monitor.public_port, when it is not 443, only <public_host>:<public_port>. Serve keeps the
        browser's Host, port and all (tailscale/tailscale@9579b9d, ipn/ipnlocal/serve.go:1028-1033)."""
        app = self.server.app
        if app.public_host is None:
            return False
        host = (self.headers.get("Host") or "").strip().lower()
        if app.public_port == 443:
            return host in (app.public_host, app.public_host + ":443")
        return host == "%s:%d" % (app.public_host, app.public_port)

    def _secure(self):
        """X-Forwarded-Proto: https, believed only on a request whose Host is the public host."""
        return self._public() and (self.headers.get("X-Forwarded-Proto") or "").strip().lower() == "https"

    def _origins(self):
        port = self.server.server_address[1]
        out = {"http://localhost:%d" % port, "http://127.0.0.1:%d" % port}
        app = self.server.app
        if app.public_host:     # a browser leaves the default port out of an Origin, so 443 is the bare name
            out.add("https://" + app.public_host + ("" if app.public_port == 443 else ":%d" % app.public_port))
        return out

    def _cookie(self, secret, max_age):
        return "%s=%s; HttpOnly; SameSite=Strict; Path=/; Max-Age=%d%s" % (COOKIE_NAME, secret, max_age,
                                                                            "; Secure" if self._secure() else "")

    def _guard(self):
        """Host check against DNS rebinding. True when the request may proceed."""
        if not self._allowed_host():
            self.close_connection = True
            self._text(421, "misdirected request: use http://localhost:%d" % self.server.server_address[1])
            return False
        return True

    # -------------------------------------------------------------- login
    def _signed_in(self):
        """v21.1 (K1): True when the request is signed in: by the front door (its secret and a listed user, on every
        request; the user kept in self._door), else by a remembered device's cookie (_cookie_ok). A front door's header
        with no secret, a wrong one or an unlisted user is any unsigned request, and counts as a wrong try toward the
        logins' lock. The lock is for guessable tokens and codes: it never shuts out the right secret and a listed user,
        so a process sending wrong headers cannot lock the owner out (v21.1's first review)."""
        app = self.server.app
        self._door = None
        door = app.front_door
        if door is not None:
            try:
                got, user = door.check(self.headers)
            except Exception:
                got, user = "wrong", None
            if got == "in":                  # the first review: the lock never shuts the right secret out
                self._device, self._secret, self._door = None, None, user
                return True
            if got == "wrong":
                app.devices.wrong_try()
        return self._cookie_ok()

    def _origin_ok(self):
        """A write's Origin: one of this monitor's own (_origins), or none from a browser signed in by a cookie (as
        before). v21.1 (K1): a write the front door signed in must carry one, since the proxy adds its secret to
        whatever reaches it and a browser sends Origin on every POST."""
        origin = self.headers.get("Origin")
        if origin is None:
            return getattr(self, "_door", None) is None
        return origin in self._origins()

    def _cookie_ok(self):
        """True when the request carries a remembered device's secret in the login cookie (v16.4; the device is kept in
        self._device). A malformed Cookie header is no cookie. v21.1 (K2): the cookie is found by its own name whatever
        else the header holds (cookie_values), and each value of that name is tried."""
        self._device, self._secret = None, None
        try:
            for value in cookie_values(self.headers.get_all("Cookie") or [], COOKIE_NAME):
                device = self.server.app.devices.check(value)
                if device is not None:
                    self._device, self._secret = device, value
                    return True
            return False
        except Exception:
            return False

    @staticmethod
    def _protected(raw):
        """/api/* (except POST /api/login, handled before this is asked, and GET /api/login-options) and /events need
        the cookie."""
        p = unquote(raw)
        if raw == "/api/login-options":
            return False
        return raw.startswith("/api/") or p.startswith("/api/") or p == "/events" or raw == "/events"

    def _unauthorized(self):
        self.close_connection = True
        self._json(401, {"error": "unauthorized"})

    def _drain(self, n):
        try:
            self.connection.settimeout(2)
            self.rfile.read(n)
        except OSError:
            pass

    def _body(self):
        """A small JSON object from the request's body -> (doc, None), or (None, (status, error)) to answer."""
        cl = self.headers.get("Content-Length")
        if cl is None:
            return None, (411, "length required")
        cl = cl.strip()
        if not (cl.isascii() and cl.isdigit()):
            return None, (400, "bad request")
        n = int(cl)
        if n > LOGIN_MAX_BODY:
            if n <= 65536:
                self._drain(n)   # a client that sent its body gets to read the answer; a huge claim is just closed on
            return None, (413, "too large")
        body = self.rfile.read(n) if n else b""
        if len(body) != n:
            return None, (400, "bad request")
        try:
            doc = json.loads(body.decode("utf-8"))
        except (ValueError, RecursionError):    # UnicodeDecodeError is a ValueError
            return None, (400, "bad request")
        if not isinstance(doc, dict):
            return None, (400, "bad request")
        return doc, None

    def _login(self):
        """POST /api/login {"token": "..."} or {"code": "..."}, with "name" and "days" (30, 90, 365 or "never") if
        given -> 204 + Set-Cookie for a new device (v16.4), 401 for a wrong token or code, 429 over the limit,
        400/411/413 for a bad request."""
        self.close_connection = True
        app = self.server.app
        if app.devices.locked():
            return self._json(429, {"error": "too many tries: wait a minute"})
        doc, bad = self._body()
        if bad:
            return self._json(bad[0], {"error": bad[1]})
        token, code = doc.get("token"), doc.get("code")
        if not (isinstance(token, str) or isinstance(code, str)) or (token is not None and code is not None):
            return self._json(400, {"error": "bad request"})
        name = doc.get("name")
        if name is not None and not isinstance(name, str):
            return self._json(400, {"error": "bad request"})
        try:
            days = devices_mod.offered(doc["days"]) if "days" in doc else None
        except ValueError as problem:
            return self._json(400, {"error": str(problem)})
        if token is not None:
            ok, carried = token_matches(token, app.token), None
        else:
            ok, carried = app.devices.take_code(code)
        days = days or carried or app.device_days
        if not ok:
            app.devices.wrong_try()
            return self._json(401, {"error": "unauthorized"})
        secret, device = app.devices.add(name if name and name.strip() else
                                         devices_mod.browser_name(self.headers.get("User-Agent")), days)
        self.send_response(204)
        self.send_header("Set-Cookie", self._cookie(secret, devices_mod.Devices.max_age(device, app.clock())))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def _device_post(self, raw):
        """v16.4: POST /api/devices/pair, /api/devices/<id>/revoke, /api/devices/<id>/lifetime {"days": ...}, from a
        logged-in device on this host's own origin."""
        app = self.server.app
        self.close_connection = True
        if not self._origin_ok():
            return self._json(403, {"error": "cross-origin request refused"})
        doc, bad = self._body()
        if bad:
            return self._json(bad[0], {"error": bad[1]})
        if raw == "/api/devices/pair":
            try:
                days = devices_mod.offered(doc["days"]) if "days" in doc else None
            except ValueError as problem:
                return self._json(400, {"error": str(problem)})
            code, expires = app.devices.new_code(days)
            return self._json(200, {"code": code, "expires": expires})
        m = DEVICE_ROUTE.match(raw)
        if not m:
            return self._text(405, "method not allowed")
        try:
            if m.group(2) == "revoke":
                if not app.devices.revoke(m.group(1)):
                    return self._json(404, {"error": "no such device"})
                return self._send(204, b"", "text/plain; charset=utf-8")
            done = app.devices.set_lifetime(m.group(1), devices_mod.offered(doc.get("days")))
        except devices_mod.Unreadable as problem:      # v21.1 (the first review): undone when the record reads again
            return self._json(409, {"error": str(problem)})
        except ValueError as problem:
            return self._json(400, {"error": str(problem)})
        if not done:
            return self._json(404, {"error": "no such device"})
        return self._send(204, b"", "text/plain; charset=utf-8")

    def _action(self, raw):
        """v18.4 (K8): POST /api/here {"minutes": <one of runs.here_lengths>} | {"end": true}, and POST /api/poke
        {"agent": <a stem of factory.toml>, "anyway": true?}, from a signed-in device on this host's own origin, the
        body capped. Fixed choices only: any other key or value is refused, so no text from the browser reaches an
        agent. Each one done is logged: the time, the device, the action."""
        app = self.server.app
        self.close_connection = True
        if app.presence is None:
            return self._json(503, {"error": "not available"})
        if not self._origin_ok():
            return self._json(403, {"error": "cross-origin request refused"})
        doc, bad = self._body()
        if bad:
            return self._json(bad[0], {"error": bad[1]})
        p = app.presence
        try:
            if raw == "/api/here":
                if doc == {"end": True}:
                    p.end()
                    action, out = "here end", {"ended": True}
                elif set(doc) == {"minutes"} and type(doc["minutes"]) is int and doc["minutes"] in p.lengths:
                    got = p.here(doc["minutes"])
                    if got.get("refused"):
                        return self._json(409, {"error": got["refused"]})
                    action = "here %d" % doc["minutes"]
                    out = {"until": got["until"], "told": len(got["told"]), "extended": bool(got["extended"])}
                else:
                    return self._json(400, {"error": 'the body is {"minutes": %s} or {"end": true}'
                                            % " | ".join(str(m) for m in p.lengths)})
            else:
                if (not set(doc) <= {"agent", "anyway"} or not isinstance(doc.get("agent"), str)
                        or doc["agent"] not in p.agents or not isinstance(doc.get("anyway", False), bool)):
                    return self._json(400, {"error": 'the body is {"agent": <an agent of factory.toml>}'})
                said = p.poke(doc["agent"], doc.get("anyway", False))
                action, out = "poke %s" % doc["agent"], {"poke": said}
        except PresenceAsk as question:
            return self._json(409, {"ask": str(question)})
        except PresenceRefused as problem:
            return self._json(409, {"error": str(problem)})
        self._log_action(action)
        if raw == "/api/here":
            out.update(app.here_block())            # the window as it is now, so the page redraws at once
        return self._json(200, out)

    def _log_action(self, action):
        app = self.server.app
        if not app.actions_log:
            return
        entry = {"t": app.clock(), "device": (self._device or {}).get("id"), "action": action}
        if getattr(self, "_door", None):         # v21.1 (K1): by the front door; never the user or the secret
            entry["by"] = "front door"
        try:
            os.makedirs(os.path.dirname(app.actions_log), mode=0o700, exist_ok=True)
            with open(app.actions_log, "a", encoding="utf-8") as h:
                h.write(json.dumps(entry, sort_keys=True) + "\n")
        except OSError:
            pass

    def do_GET(self):
        if not self._guard():
            return
        app = self.server.app
        raw = urlsplit(self.path).path
        if self._protected(raw) and not self._signed_in():
            return self._unauthorized()
        if raw.startswith("/api/mail/"):
            # GET /api/mail/{id}: the full message from the cached table, by exact id. Anything odd is a plain 404.
            rest = raw[len("/api/mail/"):]
            msg = None
            if app.mail is not None and rest and "/" not in rest:
                msg = app.mail.get(unquote(rest))
            if msg is None:
                return self._json(404, {"error": "unknown message id"})
            return self._json(200, app._asking(msg))
        if "%2f" in raw.lower() or "%5c" in raw.lower() or "%00" in raw:
            return self._text(400, "bad path")
        path = unquote(raw)
        if raw == "/api/login-options":               # v16.4: what the login form offers; nothing secret
            return self._json(200, {"lifetimes": list(devices_mod.LIFETIMES), "device_days": app.device_days})
        if path == "/api/snapshot":
            if self._device and self._device.get("expires") is None:      # v16.4: a visit renews a lasting device
                self._refresh = self._cookie(self._secret, devices_mod.NEVER_MAX_AGE)
            return self._json(200, app.snapshot())
        if path == "/api/devices":                     # v16.4: the remembered devices, never their hashes
            now = app.clock()
            mine = (self._device or {}).get("id")
            return self._json(200, {"now": now, "devices": [dict(d, this=d["id"] == mine)
                                                           for d in app.devices.listing()],
                                    "record": app.devices.status(),          # v21.1 (K2): could it be read
                                    # v21.1 (K3): how this browser is signed in, and whether the front door is on
                                    "signed_in": ({"by": "front door", "user": self._door} if self._door else
                                                  {"by": "device", "name": (self._device or {}).get("name")}),
                                    "front_door": (app.front_door.status() if app.front_door is not None else
                                                   {"on": False, "why": "off: not set (monitor.front_door_users)"}),
                                    # v17.11 (K5): the phone route Health's Devices panel explains; no secret
                                    # V20 addendum (package 20, K1): and the port Serve answers on
                                    "route": {"public_host": app.public_host, "public_port": app.public_port,
                                              "port": self.server.server_address[1]}})
        if path == "/api/history":
            code, doc = app.history_doc(urlsplit(self.path).query)
            return self._json(code, doc)
        if path == "/api/health":
            code, doc = app.health_doc(urlsplit(self.path).query)
            return self._json(code, doc)
        if path == "/api/routes":
            code, doc = app.routes_doc(urlsplit(self.path).query)
            return self._json(code, doc)
        if path == "/api/here":                     # v18.4 (K6): the window's state, for the time left on every page
            block = app.here_block()
            return self._json(200, block["here"]) if block else self._json(503, {"error": "not available"})
        if path == "/api/poke":                     # v18.4 (K8): a write, never a GET
            return self._text(405, "method not allowed")
        if path == "/api/efficiency":
            code, doc = app.efficiency_doc(urlsplit(self.path).query)
            return self._json(code, doc)
        if path in ("/api/ledger", "/api/base"):      # v15 (K8): the exports for a design session
            if app.history is None:
                return self._json(503, {"error": "history is off"})
            q = urlsplit(self.path).query
            code, doc = (base_export.base_doc(app.history, q) if path == "/api/base"
                         else base_export.ledger_doc(app.history, q, app.usage_src.tz))
            return self._json(code, doc)
        if path == "/api/answers":                    # v2.0.0 (part 5, K3)
            code, doc = app.answers_doc()
            return self._json(code, doc)
        if path == "/api/work":                       # v19.5 (K1)
            code, doc = app.work_doc()
            return self._json(code, doc)
        if path == "/api/places":                     # v21.7
            code, doc = app.places_doc()
            return self._json(code, doc)
        if path == "/api/places-record":              # v21.7: the record, for a design session, as /api/ledger
            if app.places is None:
                return self._json(503, {"error": "the board is off"})
            code, doc = base_export.places_doc(app.places.config, urlsplit(self.path).query, app.usage_src.tz)
            return self._json(code, doc)
        if path.startswith("/api/runs/"):
            code, doc = app.run_doc(path[len("/api/runs/"):])
            return self._json(code, doc)
        if path in ("/api/board", "/api/roadmap"):
            code, doc = app.board_doc(path[len("/api/"):])
            return self._json(code, doc)
        if path == "/api/design":            # v17.2 (K3): the Design screen, from the board's own pass
            code, doc = app.design_doc()
            return self._json(code, doc)
        if path == "/api/data-stack":
            doc, src = app.data_src.get()
            if src.get("ok"):
                return self._json(200, doc)
            return self._json(503, src)
        if path == "/events":
            return self._events()
        if path == "/":
            target = app.resolve_static("index.html")
        elif path == "/login":
            target = app.resolve_static("login.html")
        elif path.startswith("/static/"):
            target = app.resolve_static(path[len("/static/"):])
        else:
            target = None
        if target is None:
            return self._text(404, "not found")
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/json":
            ctype += "; charset=utf-8"
        with open(target, "rb") as f:
            self._send(200, f.read(), ctype)

    def _events(self):
        try:
            self._stream()
        except OSError:
            pass  # the client went away: the normal end of a stream

    def _stream(self):
        srv, app = self.server, self.server.app
        self.connection.settimeout(None)   # the stream only writes; the request read timeout must not end it
        sub = app.subscribe()   # registered before the headers go out: a client that has them will get every event
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.flush()
            self.close_connection = True
            next_ping = time.monotonic() + srv.ping_interval
            while not srv.stop.is_set() and not sub.lost:
                out = []
                try:
                    event, data = sub.q.get(timeout=max(0.0, min(0.2, next_ping - time.monotonic())))
                    out.append(frame(event, data))
                    while len(out) < 100:
                        try:
                            event, data = sub.q.get_nowait()
                        except queue.Empty:
                            break
                        out.append(frame(event, data))
                except queue.Empty:
                    pass
                if time.monotonic() >= next_ping:
                    out.append(": ping\n\n")
                    next_ping += srv.ping_interval
                if out:
                    self.wfile.write("".join(out).encode("utf-8"))
                    self.wfile.flush()
        finally:
            app.unsubscribe(sub)

    def do_POST(self):
        if not self._guard():
            return
        raw = urlsplit(self.path).path
        if raw == "/api/login":
            return self._login()
        if self._protected(raw) and not self._signed_in():
            return self._unauthorized()
        if raw.startswith("/api/devices/"):
            return self._device_post(raw)
        if raw in ("/api/here", "/api/poke"):        # v18.4 (K8): the dashboard's two actions on the factory
            return self._action(raw)
        if raw == "/api/answers":                    # v2.0.0 (part 5, K3): the owner's answer to one question
            return self._answer()
        r = REPLY_ROUTE.match(unquote(raw)) if "%2f" not in raw.lower() and "%5c" not in raw.lower() else None
        if r:
            return self._reply(r.group(1))
        m = HANDLED_ROUTE.match(unquote(raw)) if "%2f" not in raw.lower() and "%5c" not in raw.lower() else None
        if not m:
            return self._text(405, "method not allowed")
        self.close_connection = True   # the body is never read
        if not self.server.app.handled_enabled:
            return self._json(403, {"error": "handled POST is disabled"})
        if not self._origin_ok():
            return self._json(403, {"error": "cross-origin request refused"})
        # v15.2 (K4): the owner's letter, and its package folder, move to his handled/, as the MCP server's handled()
        # moves them. The id from the URL is never echoed; a letter is only ever one at his mailbox's root.
        cl = (self.headers.get("Content-Length") or "").strip()
        n = int(cl) if cl.isascii() and cl.isdigit() else -1
        if n < 0 or n > LOGIN_MAX_BODY:
            return self._json(400, {"error": "bad request"})
        body = self.rfile.read(n) if n else b""
        try:
            doc = json.loads(body.decode("utf-8"))
        except (ValueError, RecursionError):
            doc = None
        if not isinstance(doc, dict) or not isinstance(doc.get("handled"), bool):
            return self._json(400, {"error": 'the body is {"handled": true}'})
        if doc["handled"] is False:
            return self._json(400, {"error": "a handled letter stays handled: a letter is filed one way"})
        app = self.server.app
        if app.mail is None:
            return self._json(404, {"error": "unknown message id"})
        with app.lock:
            moved = app.mail.mark_handled(m.group(1))
        if moved == "unknown":
            return self._json(404, {"error": "unknown message id"})
        if moved == "already":
            return self._json(409, {"error": "already handled"})
        app.poll_mail()
        msg = app.mail.message(m.group(1))
        return self._json(200, app._asking(msg) if msg else {"id": m.group(1), "handled": True})

    def _answer(self):
        """v2.0.0 (part 5, K3): POST /api/answers {"kind": "question" | "gap" | "vault" | "delivery", "id": "...", "answer": "...", "since": when the
        one he read was raised, or null}: the owner's answer to one open question, written as `factory board answer` writes it (bin/owneranswers.py). The checks are
        a mail reply's: the Handled switch, a signed-in device, this host's own origin, a capped body never logged. An
        item settled meanwhile is 409, in the words of what stands, and nothing is written. It runs no command."""
        self.close_connection = True
        app = self.server.app
        if not app.handled_enabled:
            return self._json(403, {"error": "answers are off (monitor.handled)"})
        if app.answers is None:
            return self._json(503, {"error": "not available"})
        if self._public() and getattr(self, "_device", None) is None and getattr(self, "_door", None) is None:
            return self._json(401, {"error": "unauthorized"})
        if not self._origin_ok():
            return self._json(403, {"error": "cross-origin request refused"})
        most = app.answers.max_chars
        cl = (self.headers.get("Content-Length") or "").strip()
        n = int(cl) if cl.isascii() and cl.isdigit() else -1
        if n < 0 or n > most * 6 + 4096:              # a character is at most six bytes of JSON
            return self._json(413 if n > 0 else 400, {"error": "an answer is at most %d characters" % most})
        try:
            doc = json.loads(self.rfile.read(n).decode("utf-8")) if n else None
        except (ValueError, RecursionError):
            doc = None
        since = doc.pop("since", None) if isinstance(doc, dict) else None
        if not isinstance(doc, dict) or set(doc) != {"kind", "id", "answer"} or not all(isinstance(v, str) for v in doc.values()) \
                or not (since is None or type(since) in (int, float)):
            return self._json(400, {"error": 'the body is {"kind": "...", "id": "...", "answer": "...", "since": a time or null}'})
        sys.stderr.write("answer %d chars\n" % len(doc["answer"]))
        if len(doc["answer"]) > most:
            return self._json(413, {"error": "an answer is at most %d characters" % most})
        if not doc["answer"].strip():
            return self._json(400, {"error": "the answer is empty"})
        status, out = app.answer(doc["kind"], doc["id"], doc["answer"], since)
        if status == 200:
            self._log_action("answer %s" % doc["kind"])      # which kind, never a title or a word of it
        return self._json(status, out)

    def _reply(self, mid):
        """v17.1 (K5): POST /api/mail/{id}/reply {"body": "...", "asking": "<an opening>", "handled": true}. Only under
        the Handled switch, from a logged-in device (the server's own screen, or a paired one: _protected checked the
        cookie), same-origin. The body is never logged: the log line is its length."""
        self.close_connection = True
        app = self.server.app
        if not app.handled_enabled or app.mail is None:
            return self._json(403, {"error": "replies are off (monitor.handled)"})
        if self._public() and getattr(self, "_device", None) is None and getattr(self, "_door", None) is None:
            return self._json(401, {"error": "unauthorized"})
        if not self._origin_ok():
            return self._json(403, {"error": "cross-origin request refused"})
        cl = (self.headers.get("Content-Length") or "").strip()
        n = int(cl) if cl.isascii() and cl.isdigit() else -1
        if n < 0 or n > app.reply_max_chars * 4 + 4096:
            return self._json(413 if n > 0 else 400, {"error": "a reply is at most %d characters" % app.reply_max_chars})
        try:
            doc = json.loads(self.rfile.read(n).decode("utf-8")) if n else None
        except (ValueError, RecursionError, UnicodeDecodeError):
            doc = None
        lf = letterfile()
        if not isinstance(doc, dict) or not isinstance(doc.get("body"), str) \
                or not isinstance(doc.get("asking", ""), str) or not isinstance(doc.get("handled", True), bool):
            return self._json(400, {"error": 'the body is {"body": "...", "asking": "...", "handled": true}'})
        body = doc["body"]
        sys.stderr.write("reply %d chars\n" % len(body))
        if len(body) > app.reply_max_chars:
            return self._json(413, {"error": "a reply is at most %d characters" % app.reply_max_chars})
        if not body.strip():
            return self._json(400, {"error": "the reply is empty"})
        asking = doc.get("asking") or "awareness, no action"
        if asking not in lf.OPENINGS:
            return self._json(400, {"error": "asking for is one of: " + "; ".join(lf.OPENINGS)})
        status, out = app.reply(mid, body, asking, doc.get("handled", True))
        return self._json(status, out)

    def _no(self):
        if self._guard():
            self._text(405, "method not allowed")

    do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no

    def log_request(self, code="-", size="-"):
        # METHOD and STATUS only: never the path, query, id, header or body (a path can carry a mail id).
        sys.stderr.write("%s %s\n" % (self.command or "-", code))

    def log_error(self, fmt, *args):
        pass

    def log_message(self, fmt, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, app, ping_interval=PING_INTERVAL, request_timeout=REQUEST_TIMEOUT):
        super().__init__(addr, Handler)
        self.request_timeout = request_timeout
        self.app = app
        self.ping_interval = ping_interval
        self.stop = threading.Event()
        self.errors = []

    def server_close(self):
        self.stop.set()
        super().server_close()

    def handle_error(self, request, client_address):
        self.errors.append(sys.exc_info()[1])
        super().handle_error(request, client_address)


def expand_runtime(path):
    """A setting's path with ~ and $VARS expanded; $XDG_RUNTIME_DIR and $XDG_STATE_HOME fall back to ~/.local/state when
    unset (so a socket or database never lands in a relative folder)."""
    fallback = os.path.join(os.path.expanduser("~"), ".local", "state")
    for var in ("XDG_RUNTIME_DIR", "XDG_STATE_HOME"):
        if not os.environ.get(var):
            path = path.replace("${%s}" % var, fallback).replace("$%s" % var, fallback)
    return os.path.expanduser(os.path.expandvars(path))


def default_socket_path(folder="factory-monitor"):
    run = os.environ.get("XDG_RUNTIME_DIR")
    if run:
        return os.path.join(run, folder, "mod.sock")
    return os.path.join(os.path.expanduser("~"), ".local", "state", folder, "mod.sock")


MODEL_FAMILY = re.compile(r"(opus|sonnet|haiku|fable)", re.I)


def model_family(value):
    """The second review of #49 (figures 7): a model's family label, as the mod's `modelLabel` (names.js) gives it: a
    full id (claude-opus-4-5) or a quoted alias ("haiku") is its family (Opus, Haiku); a value naming none (inherit,
    default) is None."""
    m = MODEL_FAMILY.search(value) if isinstance(value, str) else None
    return m.group(1).capitalize() if m else None


class said_if_it_ends:
    """The first-day faults brief (K1): a loop's thread that ends for any reason but the collector's own stop says so,
    on stderr (the pane), with the type only."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        return self

    def __exit__(self, kind, value, tb):
        if kind is not None:
            sys.stderr.write("%s loop stopped: %s\n" % (self.name, kind.__name__))
            sys.stderr.flush()
        return False


def thread_dump():
    """K1: what each of the collector's threads is doing: its name and its stack frames (file, line, function and the
    line's code), nothing of its locals. -> text."""
    import traceback
    frames = sys._current_frames()
    out = []
    for t in sorted(threading.enumerate(), key=lambda t: t.name):
        frame = frames.get(t.ident)
        out.append('thread "%s"%s' % (t.name, " (daemon)" if t.daemon else ""))
        if frame is not None:
            out.extend(line.rstrip("\n") for line in traceback.format_stack(frame))
        out.append("")
    return "\n".join(out)


def on_thread_dump(path):
    """K1: on SIGUSR1 the collector writes thread_dump() to `path` (owner-only), and says where on stderr. The watcher
    asks before it restarts a collector whose heartbeat has stopped (bin/monitorwatch.py)."""
    def dump(*_):
        try:
            text = "%s\n%s" % (time.strftime("%Y-%m-%dT%H:%M:%S%z"), thread_dump())
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            tmp = path + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp, path)
            sys.stderr.write("thread dump written to %s\n" % path)
        except OSError as e:
            sys.stderr.write("thread dump failed: %s\n" % type(e).__name__)
        sys.stderr.flush()
    signal.signal(signal.SIGUSR1, dump)
    stacks(os.path.join(os.path.dirname(path), FAULT_DUMP))


STACKS_KEEP = 1 << 20  # v20.6: bytes of stack dumps kept across starts
_STACKS = []          # v20.6: the open file faulthandler writes to; kept for the process's life


def stacks(path):
    """v20.6: twice the first factory's collector stopped beating and wrote no threads.txt when asked: its Python
    handler runs only between two bytecodes of the main thread, so an interpreter stuck in one C call (or holding the
    GIL) never runs it. faulthandler's handler is C: on the same SIGUSR1 it writes every thread's stack to `path` at
    once, stuck or not, then hands the signal on to the Python handler (chain). The file (owner-only) is appended to,
    never emptied by a start, so the collector the watcher starts next keeps what the stuck one wrote; each start writes
    one line naming itself, and a file past STACKS_KEEP bytes starts afresh. Nothing of a frame's locals is written.
    -> path, or None."""
    import faulthandler
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        big = os.path.exists(path) and os.path.getsize(path) > STACKS_KEEP
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | (os.O_TRUNC if big else 0), 0o600)
        handle = os.fdopen(fd, "w")
        handle.write("--- collector %d started %s\n" % (os.getpid(), time.strftime("%Y-%m-%dT%H:%M:%S%z")))
        handle.flush()
        faulthandler.register(signal.SIGUSR1, file=handle, all_threads=True, chain=True)
    except (OSError, ValueError, RuntimeError) as e:
        sys.stderr.write("stack dump not set up: %s\n" % type(e).__name__)
        return None
    _STACKS[:] = [handle]
    return path


def subagent_model_of(lookup):
    """v15 (K3, K6): the ledger's model for a subagent's row: lookup(parent, subagent type) -> the model its definition
    names (subagent_models, or a trial), or None. `inherit`, none, or not a subagent: None, the row's own (its parent's).
    The second review of #49 (figures 7): the value is reduced to its family (model_family); one naming no family is
    None, its parent's."""
    def model_of(a):
        if a.get("kind") != "subagent":
            return None
        return model_family(lookup(a.get("parent"), a.get("name")))
    return model_of


def subagent_lookup(config):
    """The first review of #49 (figures 1): lookup(parent, subagent type) -> the model the subagent runs on, for every
    type (fleetmodels.recorded_model: a trial, the override, its definition's line), or None (its parent's). Rows
    already stored keep the model they were recorded with."""
    def lookup(parent, name):
        import fleetmodels
        return fleetmodels.recorded_model(config, parent, name)
    return lookup


USAGE_BY = ("agent", "worker", "model", "activity")


def figures_extra(app, config, clock=time.time):
    """v18.7 (K3): the figures file's sources beyond the screens: `times` (the kit's records, with their hourly rows),
    and (the review of #40, item 2, K3.2) `usage_hourly`, the ledger's weighted tokens by the hour over the same
    window, for the series tool."""
    extra = {}
    try:
        kit_bin = os.path.join(site.KIT, "bin")
        if kit_bin not in sys.path:
            sys.path.insert(0, kit_bin)
        import factorytimes
    except ImportError:
        return extra
    extra["times"] = lambda: factorytimes.collect(config)
    if getattr(app, "efficiency", None) is not None:
        def usage_hourly():
            since = clock() - factorytimes.SERIES_DAYS * 86400.0
            got = factorytimes.hourly(app.efficiency.usage_events(since), USAGE_BY, digits=1)
            hours = getattr(app.efficiency, "incomplete_hours", None)     # v19.2 (A8): hours holding a marked row
            got["incomplete"] = hours(since) if hours is not None else []
            return got
        extra["usage_hourly"] = usage_hourly
    return extra


def work_of(config, history, app):
    """v19.5 (K1): the document of work, with each agent of the roster (its type, and the snapshot's model and state)
    and the kit's upgrades as the roadmap reads them."""
    def agents():
        snap = {a.get("id"): a for a in (app.snapshot() or {}).get("agents") or [] if isinstance(a, dict)}
        return [{"name": n, "type": (spec or {}).get("type"), "model": (snap.get(n) or {}).get("model"),
                 "doing": (snap.get(n) or {}).get("state")} for n, spec in sorted((config.agents or {}).items())]

    def upgrades():
        if app.board is None:
            return []
        code, doc = app.board.roadmap_doc()
        ups = (doc.get("upgrades") or []) if code == 200 else []
        # v21 (repair p3): the page reads version and day; Health's upgrades carry short and d. K8: oldest first, a
        # day's in release order (a catch-up and a point release on one day), each with the releases it carried
        ups = sorted(ups, key=lambda u: (u.get("d") or "", efficiency.release_key(u.get("short"))))
        return [{"version": u.get("short"), "day": u.get("d"),
                 "carried": [c.get("release") for c in u.get("carried") or [] if isinstance(c, dict)]} for u in ups]
    usage = getattr(app, "usage_src", None)      # the review of #47 (data 8): days in the factory's time zone
    return work_source.WorkSource(config, store=history, agents=agents, upgrades=upgrades,
                                  tz=getattr(usage, "tz", None), wait=kept.REQUEST_WAIT)     # v21 (K8)


def efficiency_of(config, vault_dir, history, app):
    """v15 (K5): the Efficiency screen's source, from the factory's layout: its roster's types, its crew repositories,
    the run queue, the kit. The Roadmap's goals and Health's upgrades feed its timeline."""
    import fleetkit
    tz = app.usage_src.tz

    def goals():
        code, doc = app.board.roadmap_doc() if app.board is not None else (503, {})
        return efficiency_source.goals_from_roadmap(doc) if code == 200 else []

    def trials():
        import fleetmodels
        return fleetmodels.running(config)

    history.model_of = subagent_model_of(subagent_lookup(config))

    def effort_of(agent, sub):
        """v19.6 (K3): the effort factory.toml gives an agent's own session (its type's) or one of its subagents."""
        a = config.agents.get(agent)
        if not a:
            return None
        if sub:
            return (getattr(config, "subagent_effort", None) or {}).get(a["type"], {}).get(sub)
        return (getattr(config, "effort", None) or {}).get(a["type"])
    history.effort_of = effort_of

    def upgrades():
        return health_source.read_upgrades(vault_dir, config.vault["decisions"])[0] if vault_dir else []
    def checks():
        import usagecheck
        return usagecheck.records(config)
    return efficiency_source.EfficiencySource(
        vault=vault_dir, mail=config.correspondence, runs=os.path.join(config.correspondence, config.layout["runs"]),
        roster={s: a["type"] for s, a in config.agents.items()}, owner=config.owner_mailbox,
        crew={repo: trade for repo, _, trade in fleetkit.crew(config)}, names={s["dir"]: n for n, s in config.spaces.items()}, kit=site.KIT, tz=tz, store=history,
        clock=app.clock, week_start=app.week_start, goals=goals, upgrades=upgrades, trials=trials,
        export_dir=config.at_root(os.path.join(config.layout["tools_dir"], "monitor", "export")),
        capacity=config.at_root(os.path.join(config.layout["tools_dir"], "floor", "capacity.jsonl")),
        rulings=config.at_root(os.path.join(config.layout["tools_dir"], "floor", "rulings.jsonl")),      # v22.2 (K5)
        merged=config.at_root(os.path.join(config.layout["tools_dir"], "merging", "figures.jsonl")),      # v2.0.0 (part 3, K4)
        checks=checks,
        wait=kept.REQUEST_WAIT)                                                          # v21 (K8)


THREAD_DUMP = "threads.txt"
FAULT_DUMP = "threads-stuck.txt"      # v20.6: faulthandler's, written even when the interpreter is stuck


def thread_dump_path(history, config):
    """K1: beside the history database (the watcher finds it there), or under <tools_dir>/monitor without one."""
    if history is not None and history.path != ":memory:":
        return os.path.join(os.path.dirname(history.path), THREAD_DUMP)
    return config.at_root(os.path.join(config.layout["tools_dir"], "monitor", THREAD_DUMP))


def letterfile():
    """The kit's one writer of a letter (bin/letterfile.py, standard library only), v17.1 (K5)."""
    room = os.path.join(site.KIT, "bin")
    if room not in sys.path:
        sys.path.insert(0, room)
    import letterfile as lf
    return lf


class PresenceAsk(Exception):
    """v18.4 (K7): the usage gate is shut; the owner says yes first."""


class PresenceRefused(Exception):
    """v18.4 (K6, K7): not done, and why."""


class Presence:
    """v18.4 (K6, K7): bin/presence.py for the dashboard: the window's lengths and the agents, from factory.toml."""

    def __init__(self, config):
        self.config = config
        self.lengths = list(config.runs["here_lengths"])
        self.agents = sorted(config.agents)

    def _p(self):
        bin_dir = os.path.join(site.KIT, "bin")
        if bin_dir not in sys.path:
            sys.path.insert(0, bin_dir)
        import presence
        return presence

    def here(self, minutes):
        p = self._p()
        try:
            return p.here(self.config, minutes, time.time())
        except p.Refused as problem:
            raise PresenceRefused(str(problem))

    def end(self):
        return self._p().end(self.config, time.time())

    def poke(self, agent, anyway):
        p = self._p()
        try:
            return p.poke_agent(self.config, agent, time.time(), anyway=anyway, by="dashboard")
        except p.Ask as question:
            raise PresenceAsk(str(question))
        except p.Refused as problem:
            raise PresenceRefused(str(problem))

    def state(self):
        return self._p().state(self.config, time.time())


class Answers:
    """v2.0.0 (part 5, K3): bin/owneranswers.py for the dashboard: what waits for the owner, and his answer written."""

    def __init__(self, config):
        import owneranswers
        import rulings
        self._mod, self._read = owneranswers, config
        self.Refused, self.max_chars, self.mail = owneranswers.Refused, rulings.MAX_ANSWER, config.correspondence

    @property
    def _config(self):
        """factory.toml as it is now: a tracker set since the start delivers documents he is asked about. One that names another vault
        or mail folder is for the next start: his answer goes where what he reads is from."""
        import factory_config
        try:
            now = factory_config.load(self._read.path)
        except (factory_config.ConfigError, OSError):
            return self._read
        same = all(os.path.realpath(getattr(now, k)) == os.path.realpath(getattr(self._read, k)) for k in ("vault_dir", "correspondence"))
        return now if same else self._read

    def waiting(self):
        return self._mod.waiting(self._config)

    def give(self, kind, nid, text, now, since=None):
        return self._mod.give(self._config, kind, nid, text, now, since)

    def gate_is_shut(self):
        import fleetwatch
        return fleetwatch.gate_is_shut(self._config)


def answers_of(args, config):
    """The answers, or None when this monitor was started on another vault or mail folder than factory.toml's: it would show
    one and write his answer into the other."""
    for given, own in ((args.vault, config.vault_dir), (args.correspondence, config.correspondence)):
        if given and os.path.realpath(given) != os.path.realpath(own):
            return None
    return Answers(config)


def mailboxes_of(config):
    """v2.0.0 (part 5, K5): the factory's own mailboxes as factory.toml has them now: an agent made since the start is one."""
    def now():
        import factory_config
        try:
            return factory_config.load(config.path).own_mailboxes()
        except (factory_config.ConfigError, OSError):
            return config.own_mailboxes()
    return now


def reply_poke_of(config):
    """v17.1 (K5): the Reply's poke: bin/fleetagent.poke, the line every owner's command types into a session."""
    def poke(stem, path):
        import fleetagent
        return fleetagent.poke(config, stem, None, path)
    return poke


def handled_of(args, mon):
    """v15.2 (K4): the Mail screen's Handled button: monitor.handled (default on), or on with --enable-handled."""
    return bool(args.enable_handled) or bool(mon.get("handled", True))


def retention_of(args, mon):
    """v15 (K8): (history days, ledger days): the flag, else monitor.history_retention_days; the ledger's from
    monitor.ledger_retention_days. 0 keeps everything; None for a value that is neither 0 nor a number of days."""
    def days(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        return v if v >= 0 and v == v and v != float("inf") else None
    hist = args.history_retention_days if args.history_retention_days is not None else mon.get("history_retention_days", 0)
    return days(hist), days(mon.get("ledger_retention_days", 0))


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", metavar="FACTORY_TOML", help="the factory's settings (default $FACTORY_TOML, else "
                    "factory.toml beside the kit)")
    ap.add_argument("--port", type=int, default=None, help="default monitor.port")
    ap.add_argument("--meter", help="usage meter.json (default gate.meter_file)")
    ap.add_argument("--status-cmd", help="command printing the data-stack JSON, run from project.root (default "
                    "monitor.status_cmd; none: no data stack)")
    ap.add_argument("--socket", help="Unix socket for the mod (default monitor.socket)")
    ap.add_argument("--series-file", help="persist the hourly usage series here (atomic write; off by default)")
    ap.add_argument("--history-db", help="the history database (default monitor.history_db; must be outside the "
                    "repository)")
    ap.add_argument("--history-retention-days", type=float, default=None, metavar="DAYS",
                    help="delete history older than this; 0 keeps everything (default monitor.history_retention_days, 0)")
    ap.add_argument("--history-task-titles", action="store_true",
                    help="also keep agent task titles and subagent run titles in the history (off by default)")
    ap.add_argument("--no-history", action="store_true", help="keep no history (GET /api/history answers 503)")
    ap.add_argument("--static-dir", default=DEFAULT_STATIC, help=argparse.SUPPRESS)
    ap.add_argument("--poll-interval", type=float, default=POLL_INTERVAL, metavar="SECONDS")
    ap.add_argument("--enable-handled", action="store_true", help="POST /api/mail/{id}/handled on whatever monitor.handled "
                    "says (v15.2: it moves the owner's letter to handled/; the setting is on by default)")
    ap.add_argument("--mail-dir", help="the letters for the owner (default <correspondence>/<owner.mailbox>/; read-only; "
                    "*.md here are unhandled, *.md in handled/ are handled)")
    ap.add_argument("--correspondence", metavar="DIR",
                    help="the correspondence root for letters awaiting a reply (item 7; default layout.correspondence; "
                         "read-only, header lines only)")
    ap.add_argument("--awaiting-mailboxes", metavar="LIST", default=None,
                    help="comma-separated mailboxes to judge as owed (default: every folder under the correspondence root "
                         "except the frozen and broadcast folders); the others are still read for replies")
    ap.add_argument("--no-awaiting", action="store_true", help="do not read letters for awaiting replies (item 7 off)")
    ap.add_argument("--vault", metavar="DIR",
                    help="the vault root, for the Health screen's upgrades and old names (its vault.decision_log and "
                         "vault.moved_paths pages; default layout.vault; read-only)")
    ap.add_argument("--print-serve", action="store_true",
                    help="v16.4: print monitor.public_host, the port and monitor.public_port (V20 addendum, package "
                         "20) when the factory sets one (factory-monitor.sh's tailscale line), else nothing, and exit")
    ap.add_argument("--print-tmux-session", action="store_true",
                    help="print monitor.tmux_session from the factory's settings and exit (for tools/factory-monitor.sh)")
    ap.add_argument("--no-health", action="store_true",
                    help="do not compute mail health (the Health screen; GET /api/health answers 503)")
    ap.add_argument("--no-board", action="store_true",
                    help="do not read the board (the Board and Roadmap screens; GET /api/board and /api/roadmap answer 503)")
    return ap


def trials_brief(config):
    """v15 (K6): the model trials running ([{agent, sub, during, before, left}], left in whole days, rounded up)."""
    import fleetmodels
    now = fleetmodels.now()
    return [{"agent": t.get("agent"), "sub": t.get("sub"), "during": t.get("during"), "before": t.get("before"),
             "left": max(0, int(math.ceil((t.get("end", now) - now) / 86400.0)))} for t in fleetmodels.running(config)]


def citation_findings(config):
    """v16.2 (K4): Health's count of the vault's citations in the crews' repositories that break when a page moves
    (bin/citations.py: `git ls-files`, each tracked file's text; nothing is written)."""
    def count():
        import citations
        return citations.count(config)
    return count


def front_door_of(config):
    """v21.1 (K1): the front door from [monitor]'s front_door_* settings: off (it says why) until the list is set."""
    mon = config.monitor
    return front_door_mod.FrontDoor(config.at_root(mon["front_door_secret_file"]), mon["front_door_users"],
                                    mon["front_door_user_header"], mon["front_door_secret_header"])


def devices_path(config):
    """v16.4: the remembered devices, <tools_dir>/monitor/devices.json: the owner's, kept from every agent."""
    return os.path.join(config.at_root(config.layout["tools_dir"]), "monitor", "devices.json")


def kit_standing(config):
    """v14 (K6): Health's `kit vM · latest vN · K behind`, from the kit checkout's tags (bin/fleetkit.behind); v15: and
    the model trials running."""
    def standing():
        import fleetkit
        return dict(fleetkit.behind(config), trials=trials_brief(config))
    return standing


def apply_weights(mon):
    """The weights factory.toml gives (its [monitor] table, as factory_config resolved it) into the store's and the
    figures' module settings: each model family's, each kind of token's (v19.6, K4: a cache write's by its lifetime,
    cache_write_5m and cache_write_1h) and which lifetime an agent's own session and a subagent write at."""
    weights = dict(mon.get("model_weights") or {})     # by model family, lower case; "default" for any other
    if "default" in weights:
        history_store.DEFAULT_MODEL_WEIGHT = float(weights.pop("default"))
    if weights:
        history_store.MODEL_WEIGHT = {k.capitalize(): float(v) for k, v in weights.items()}
    kinds = dict(mon.get("token_weights") or {})       # v15 (K1): input, output, cache_read; the cache writes
    history_store.TOKEN_WEIGHT.update({k: float(v) for k, v in kinds.items() if k in history_store.TOKEN_WEIGHT})
    efficiency.CACHE_LIFETIME.update(mon.get("cache_lifetime") or {})


def main(argv=None):
    global COOKIE_NAME
    args = build_parser().parse_args(argv)
    try:
        config = site.load_config(args.config)
    except Exception as e:     # factory_config.ConfigError and anything below it: the settings are required
        sys.exit("cannot read the factory's settings: %s" % e)
    site.use(site.from_config(config))
    mon = config.monitor
    if args.print_tmux_session:
        print(mon["tmux_session"])
        return
    if args.print_serve:
        if mon.get("public_host"):
            print("%s %d %d" % (mon["public_host"], args.port if args.port is not None else int(mon["port"]),
                                mon.get("public_port", 443)))
        return
    COOKIE_NAME = mon["cookie_name"]
    host = mon.get("bind") or HOST
    port = args.port if args.port is not None else int(mon["port"])
    recompute = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", str(mon.get("recompute_at", "")))
    if recompute:
        health_source.RECOMPUTE_AT = (int(recompute.group(1)), int(recompute.group(2)))
    health_source.WORKING_DAY_FILES = int(mon.get("working_day_files", health_source.WORKING_DAY_FILES))
    apply_weights(mon)
    retention, ledger_retention = retention_of(args, mon)
    meter = args.meter or config.at_root(config.gate["meter_file"])
    cmd = args.status_cmd if args.status_cmd is not None else (mon.get("status_cmd") or "")
    sock = args.socket or expand_runtime(mon["socket"])
    correspondence = args.correspondence or config.correspondence
    mail_dir = args.mail_dir or os.path.join(config.correspondence, config.owner_mailbox)
    letters_dir = None if args.no_awaiting else correspondence
    health_dir = None if args.no_health else correspondence
    vault_dir = args.vault or config.vault_dir
    boxes = None
    if args.awaiting_mailboxes is not None:
        boxes = [b.strip() for b in args.awaiting_mailboxes.split(",") if b.strip()]
        if not boxes or not all(letters_source.MAILBOX_RE.fullmatch(b) for b in boxes):
            sys.exit("--awaiting-mailboxes must be a comma-separated list of mailbox folder names")
    if not args.poll_interval > 0:
        sys.exit("--poll-interval must be greater than 0")
    if retention is None or ledger_retention is None:
        sys.exit("history_retention_days and ledger_retention_days must be 0 (keep everything) or a number of days")
    token = secrets.token_urlsafe(32)   # in memory only; no flag or env var sets or shows it (a command line is visible in ps)
    history = None
    if not args.no_history:
        tz_iso = usage_source.UsageSource(meter).iso
        try:
            history = history_store.HistoryStore(args.history_db or expand_runtime(mon["history_db"]), tz_iso,
                                                 retention_days=retention, ledger_retention_days=ledger_retention,
                                                 keep_titles=args.history_task_titles, repo=REPO,
                                                 minute_bound=mon.get("ledger_minute_bound",
                                                                      history_store.LEDGER_MINUTE_BOUND))
        except (history_store.HistoryRefused, OSError, history_store.sqlite3.Error) as e:
            sys.exit("cannot open the history database: %s" % e)
    app = App(meter, status_argv=shlex.split(cmd), series_file=args.series_file, static_dir=args.static_dir,
              handled_enabled=handled_of(args, mon), mail_dir=mail_dir, token=token, history=history,
              letters_dir=letters_dir, awaiting_mailboxes=boxes, health_dir=health_dir, vault_dir=vault_dir,
              threshold=config.gate.get("threshold"), status_cwd=config.root, kit_status=kit_standing(config),
              citations=citation_findings(config), devices_path=devices_path(config),
              public_host=mon.get("public_host"), public_port=mon.get("public_port", 443),
              device_days=mon.get("device_days", 90),
              reply_poke=reply_poke_of(config), reply_max_chars=mon.get("reply_max_chars", REPLY_MAX_CHARS),
              presence=Presence(config), answers=answers_of(args, config), mailboxes=mailboxes_of(config), front_door=front_door_of(config), actions_log=config.at_root(os.path.join(config.layout["tools_dir"], "watch",
                                                                                 "dashboard-actions.jsonl")),
              board=None if args.no_board else board_source.BoardSource(
                  vault_dir, usage_source.UsageSource(meter).tz, queue=os.path.join(config.correspondence, config.layout["runs"]),
                  config=config, store=history, decisions=config.vault["decisions"], wait=kept.REQUEST_WAIT))
    if not args.no_board:                     # v19.5 (K1): the record's document of work
        app.work = work_of(config, history, app)
        app.places = places_source.PlacesSource(config, tz=app.usage_src.tz, wait=kept.REQUEST_WAIT)       # v21.7
    if history is not None and not args.no_board:
        app.efficiency = efficiency_of(config, vault_dir, history, app)
        if app.health is not None:            # v17.4 (K4): Health's rules edits, from the same records
            app.health.rules_edits = lambda: (app.efficiency.records or {}).get("rules_edits") or []
    ingest = agent_ingest.IngestServer(app.fleet, sock)
    try:
        ingest.start()
    except (agent_ingest.SocketRefused, OSError) as e:
        sys.exit("cannot start the agent socket: %s" % e)
    srv = Server((host, port), app)
    threading.Thread(target=app.poll_loop, args=(args.poll_interval,), daemon=True).start()
    threading.Thread(target=app.mail_loop, daemon=True).start()
    if history is not None:
        threading.Thread(target=app.history_loop, daemon=True).start()
    if app.board is not None:
        threading.Thread(target=app.board_loop, daemon=True).start()
    mcp = getattr(config, "mcp", None) or {} if config is not None else {}
    if mcp.get("enabled"):     # v18.7 (K3): the figures the factory's MCP server's tools read, each poll
        where = config.at_root(os.path.join(config.layout["tools_dir"], "monitor", "figures.json"))
        extra = figures_extra(app, config)
        threading.Thread(target=figures.loop, args=(app, where, args.poll_interval, app.stop, extra),
                         daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=srv.shutdown, daemon=True).start())
    on_thread_dump(thread_dump_path(history, config))     # K1 (first-day faults): what each thread does, on request
    if app.letters is None:
        letters = "off"
    else:   # counts only: no letter's name or path is ever printed
        st = app.letters.status()
        letters = ("%d mailboxes, %d letters" % (st["mailboxes"], st["letters"]) if st["ok"] else st["error"]) + \
            ("" if boxes is None else " (--awaiting-mailboxes)")
    if app.health is None:
        health = "off"
    else:   # counts only, as for the letters
        st = app.health.status()
        src = (app.health.doc or {}).get("sources", {}).get("mail", {})
        health = ("%d letter files, %d upgrades, %d old names" % (src.get("letters", 0), src.get("upgrades", 0),
                                                                  src.get("aliases", 0)) if st["ok"] else st["error"])
    print("serving on http://localhost:%d (bound %s); meter %s; socket %s; history %s; letters %s; health %s; handled POST %s"
          % (srv.server_address[1], host, meter, sock,
             "off" if history is None else "%s (%s%s)" % (history.path, "kept whole" if not retention else "%g days" % retention,
                                                         ", with task titles" if args.history_task_titles else ""),
             letters, health, "on (moves the owner's letter to handled/)" if handled_of(args, mon) else "off"), flush=True)
    announce_login(srv.server_address[1], token)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop.set()
        ingest.close()
        srv.server_close()
        if history is not None:
            history.close()


if __name__ == "__main__":
    main()
