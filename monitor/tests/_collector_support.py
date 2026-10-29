"""Shared helpers for tests/test_collector_*.py. Everything lives under temp dirs; the only program ever executed is a
fake status script written into one of them. Nothing here touches the real meter, data or status command."""
import calendar
import datetime
import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REPO, "collector"))

import agent_ingest      # noqa: E402,F401
import collector         # noqa: E402,F401
import datastack_source  # noqa: E402,F401
import factory_site      # noqa: E402,F401
import usage_source      # noqa: E402,F401

import _samples          # noqa: E402

# Every collector test runs against the toy factory (tests/_samples.py); a test that needs another site sets its own.
factory_site.use(_samples.toy_site())

# A fake token for tests (the real one is random and printed once at start). Not a secret.
TOKEN = "test-token-NOT-A-REAL-SECRET-0123456789abcdefghij"

# 2026-10-15 05:00 in the toy factory's zone (UTC-4, summer time) = 09:00 UTC
RESETS = calendar.timegm((2026, 10, 15, 9, 0, 0))


def epoch(y, mo, d, h=0, mi=0, s=0):
    return calendar.timegm((y, mo, d, h, mi, s))


class Clock:
    def __init__(self, t=None):
        self.t = float(RESETS - 3 * 86400 if t is None else t)

    def __call__(self):
        return self.t


class Tree:
    """A temp dir with a meter dir, a fake status script and a short socket dir."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="fmc-")
        self.meter_dir = os.path.join(self.root, "usage")
        os.mkdir(self.meter_dir)
        self.meter = os.path.join(self.meter_dir, "meter.json")
        self.threshold = os.path.join(self.meter_dir, "threshold")
        self.counter = os.path.join(self.root, "runs")
        self.status = os.path.join(self.root, "fake-status")
        self.static = os.path.join(self.root, "static")
        os.mkdir(self.static)
        with open(os.path.join(self.static, "index.html"), "w") as h:
            h.write("<!doctype html><title>t</title>")
        self.sockdir = os.path.join(self.root, "s")
        self.sock = os.path.join(self.sockdir, "mod.sock")
        self.write_status(stdout='{"schema": 1}')

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def write_meter(self, used=15.8, resets=RESETS, observed=None, raw=None):
        if raw is None:
            raw = json.dumps({"used_percentage": used, "resets_at": resets,
                              "observed_at": RESETS - 3 * 86400 - 192 if observed is None else observed})
        with open(self.meter, "w") as h:
            h.write(raw)

    def write_status(self, stdout="", exit_code=0, sleep=0, stderr=""):
        """A fake status command: counts its runs in a file, prints `stdout` bytes-for-bytes, exits with exit_code."""
        body = ("#!%s\nimport sys, time\nopen(%r, 'a').write('x')\n" % (sys.executable, self.counter)
                + ("time.sleep(%r)\n" % sleep if sleep else "")
                + "sys.stderr.write(%r)\nsys.stdout.write(%r)\nsys.exit(%d)\n" % (stderr, stdout, exit_code))
        with open(self.status, "w") as h:
            h.write(body)
        os.chmod(self.status, 0o755)

    def factory_toml(self, **kw):
        """A toy factory.toml rooted at this tree (tests/_samples.py) -> its path, for --config."""
        path = os.path.join(self.root, "factory.toml")
        with open(path, "w") as h:
            h.write(_samples.toy_factory_toml(self.root, meter=self.meter, **kw))
        return path

    def runs(self):
        try:
            with open(self.counter) as h:
                return len(h.read())
        except FileNotFoundError:
            return 0

    def app(self, clock=None, **kw):
        kw.setdefault("status_argv", [self.status])
        kw.setdefault("static_dir", self.static)
        kw.setdefault("token", TOKEN)
        return collector.App(self.meter, clock=clock or Clock(), **kw)


def wait_for(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


class Http:
    """A collector.Server on 127.0.0.1:0 in a thread; closed by .close().

    Logs in once through POST /api/login (login=True) and keeps the cookie in .cookie; request() sends it unless
    auth=False or the caller passes its own Cookie header. login=False leaves .cookie empty."""

    def __init__(self, app, ping_interval=15.0, login=True):
        self.srv = collector.Server(("127.0.0.1", 0), app, ping_interval=ping_interval)
        self.port = self.srv.server_address[1]
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.t.start()
        self.cookie = None
        if login:
            self.cookie = self.login(app.token)

    def login(self, token):
        """POST /api/login -> the 'name=value' cookie pair to send back, or None when the login was refused."""
        st, h, _ = self.request("POST", "/api/login", auth=False, body=json.dumps({"token": token}).encode("utf-8"))
        if st != 204:
            return None
        return h["set-cookie"].split(";", 1)[0]

    def request(self, method, path, host="default", headers=None, body=None, auth=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        if host == "default":
            host = "localhost:%d" % self.port
        if host is not None:
            c.putheader("Host", host)
        headers = dict(headers or {})
        if auth and self.cookie and not any(k.lower() == "cookie" for k in headers):
            headers["Cookie"] = self.cookie
        for k, v in headers.items():
            c.putheader(k, v)
        c.putheader("Content-Length", str(len(body or b"")))
        c.endheaders(body or b"")
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders()), data

    def get_json(self, path):
        st, _, data = self.request("GET", path)
        return st, json.loads(data.decode("utf-8"))

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.t.join(5)


class UnixConn(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=5)
        self.path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect(self.path)
        self.sock = s


def request(path, method="POST", url="/v1/events", body=b"", headers=None, length="auto"):
    """One HTTP request over the Unix socket -> (status, headers, body bytes)."""
    c = UnixConn(path)
    try:
        c.putrequest(method, url)
        for k, v in (headers or {}).items():
            c.putheader(k, v)
        if length == "auto":
            length = str(len(body))
        if length is not None:
            c.putheader("Content-Length", length)
        # A refusal (411, 413) is written and the connection closed without reading the body, so the body's send can
        # hit the closed socket. The reply is already in our buffer: read it. If none came, getresponse() raises.
        try:
            c.endheaders(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        r = c.getresponse()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders()), r.read()
    finally:
        c.close()


def post(path, *objs):
    """POST the objects (dicts, or raw bytes lines) as NDJSON -> status."""
    body = b"".join((o if isinstance(o, bytes) else json.dumps(o).encode("utf-8")) + b"\n" for o in objs)
    return request(path, body=body, headers={"Content-Type": "application/x-ndjson"})[0]


def ev(event, session="s1", **kw):
    d = {"v": 1, "event": event, "session": session}
    d.update(kw)
    return d


def hello(agent="pipeworks", model="Opus", session="s1"):
    return ev("hello", session, agent=agent, model=model)
