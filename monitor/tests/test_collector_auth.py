"""the bearer-style token and cookie login. Everything is a temp dir and 127.0.0.1:0; the subprocess test
starts the real collector.py with every path pointed into a temp dir (never the real meter, mail tree or status command)."""
import contextlib
import http.client
import io
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import unittest

from _collector_support import (REPO, TOKEN, Clock, Http, Tree, agent_ingest, collector, ev, hello, post, wait_for)

COLLECTOR_PY = os.path.join(REPO, "collector", "collector.py")
PROTECTED_GET = ("/api/snapshot", "/api/data-stack", "/api/mail/anything", "/api/mail/", "/api/nope", "/events",
                 "/api/mail/%2e%2e", "/api/snapshot?x=1")
UNAUTHORIZED = {"error": "unauthorized"}


def scan_for(needle, *roots):
    """Paths of files under the roots (skipping .git) whose bytes contain needle."""
    needle = needle.encode("utf-8")
    hits = []
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x != ".git"]
            for f in files:
                p = os.path.join(d, f)
                try:
                    with open(p, "rb") as f:
                        if needle in f.read():
                            hits.append(p)
                except OSError:
                    pass
    return hits


class AuthBase(unittest.TestCase):
    token = TOKEN

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.t.write_status(stdout='{"schema": 1, "stats": {}}')
        self.clock = Clock()
        self.app = self.t.app(clock=self.clock, token=self.token, static_dir=collector.DEFAULT_STATIC)
        self.ing = agent_ingest.IngestServer(self.app.fleet, self.t.sock)
        self.ing.start()
        self.addCleanup(self.ing.close)
        self.http = Http(self.app, ping_interval=0.3, login=False)
        self.addCleanup(self.http.close)

    def login_post(self, raw, **kw):
        return self.http.request("POST", "/api/login", auth=False, body=raw, **kw)

    def signed_in(self):
        self.http.cookie = self.http.login(self.token)
        self.assertIsNotNone(self.http.cookie)


class NoCookie(AuthBase):
    def test_protected_routes_are_401_without_a_cookie(self):
        for p in PROTECTED_GET:
            st, h, body = self.http.request("GET", p)
            self.assertEqual(st, 401, p)
            self.assertEqual(json.loads(body), UNAUTHORIZED, p)
            self.assertNotIn(self.token.encode(), body)
            self.assertNotIn("set-cookie", h)
        for m, p in (("POST", "/api/mail/x/handled"), ("POST", "/api/snapshot"), ("POST", "/api/login/")):
            self.assertEqual(self.http.request(m, p, body=b"{}", auth=False)[0], 401, (m, p))

    def test_page_login_and_static_need_no_cookie(self):
        for p in ("/", "/login", "/static/app.js", "/static/login.js", "/static/login.html", "/static/app.css",
                  "/static/tokens.css"):
            self.assertEqual(self.http.request("GET", p)[0], 200, p)
        self.assertEqual(self.http.request("GET", "/static/missing.js")[0], 404)
        self.assertEqual(self.http.request("GET", "/nope")[0], 404)

    def test_login_page_is_static_with_no_inline_script_and_no_external_request(self):
        st, h, body = self.http.request("GET", "/login")
        self.assertEqual((st, h["content-type"]), (200, "text/html; charset=utf-8"))
        html = body.decode("utf-8")
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S):
            self.assertIn('src="/static/login.js"', m.group(1))
            self.assertEqual(m.group(2).strip(), "")
        self.assertNotRegex(html, r"https?://|\bon[a-z]+=\"")
        self.assertNotIn(self.token, html)
        with open(os.path.join(REPO, "static", "login.html"), "rb") as f:
            self.assertEqual(body, f.read())

    def test_unix_socket_ingest_needs_no_cookie(self):
        self.assertEqual(post(self.t.sock, hello("trove", "Opus"), ev("state", state="working")), 204)
        self.assertTrue(wait_for(lambda: self.app.fleet.status().get("ok") is True))
        self.signed_in()
        trove = [x for x in self.http.get_json("/api/snapshot")[1]["agents"] if x["id"] == "trove"]
        self.assertEqual([x["state"] for x in trove], ["working"])


class Login(AuthBase):
    def assert_refused(self, raw, want, **kw):
        st, h, body = self.login_post(raw, **kw)
        self.assertEqual(st, want, raw[:40])
        self.assertNotIn("set-cookie", h)
        self.assertNotIn(self.token.encode(), body)
        # still no access afterwards
        self.assertEqual(self.http.request("GET", "/api/snapshot")[0], 401)
        return body

    def test_wrong_and_empty_tokens_are_401_with_no_hint(self):
        for tok in ("wrong", "", self.token + "x", self.token[:-1], self.token.upper(), " " + self.token,
                    "tökén", "\ud800", "\u0000", "x" * 900):
            body = self.assert_refused(json.dumps({"token": tok}).encode("utf-8"), 401)
            self.assertEqual(json.loads(body), UNAUTHORIZED)
        self.assert_refused(b'{"token": "\\ud800"}', 401)

    def test_malformed_bodies(self):
        for raw, want in ((b"", 400), (b"not json", 400), (b"[]", 400), (b"null", 400), (b'"' + TOKEN.encode() + b'"', 400),
                          (b"{}", 400), (b'{"token": 5}', 400), (b'{"token": null}', 400), (b'{"token": ["a"]}', 400),
                          (b'{"tok": "a"}', 400), (b"\xff\xfe\x00", 400), (b"[" * 500, 400), (b'{"token": ', 400)):
            self.assert_refused(raw, want)

    def test_oversize_body_is_413(self):
        self.assert_refused(json.dumps({"token": "a" * 2000}).encode(), 413)
        self.assert_refused(json.dumps({"token": self.token, "pad": "a" * 1100}).encode(), 413)
        # the limit is on the declared length: exactly 1024 bytes is read (and refused here for being no token)
        raw = json.dumps({"token": "a" * 1000}).encode()
        raw += b" " * (1024 - len(raw))
        self.assertEqual(len(raw), 1024)
        self.assert_refused(raw, 401)

    def test_content_length_is_required_and_must_be_a_number(self):
        def raw_request(extra):
            s = socket.create_connection(("127.0.0.1", self.http.port), timeout=5)
            try:
                s.sendall(("POST /api/login HTTP/1.1\r\nHost: localhost:%d\r\n%s\r\n" % (self.http.port, extra)).encode())
                data = b""
                while True:
                    c = s.recv(4096)
                    if not c:
                        break
                    data += c
                return data
            finally:
                s.close()
        data = raw_request("")
        self.assertRegex(data.split(b"\r\n", 1)[0], rb" 411 ")
        self.assertNotIn(b"Set-Cookie", data)
        self.assertRegex(raw_request("Content-Length: abc\r\n").split(b"\r\n", 1)[0], rb" 400 ")
        self.assertRegex(raw_request("Content-Length: -5\r\n").split(b"\r\n", 1)[0], rb" 400 ")
        self.assertRegex(raw_request("Content-Length: 99999999999\r\n").split(b"\r\n", 1)[0], rb" 413 ")
        self.assertRegex(raw_request("Transfer-Encoding: chunked\r\n").split(b"\r\n", 1)[0], rb" 411 ")

    def test_right_token_sets_a_device_cookie_with_its_lifetime(self):
        # v16.4: the cookie is a remembered device's secret, never the token, and lasts the device's lifetime
        st, h, body = self.login_post(json.dumps({"token": self.token}).encode())
        self.assertEqual((st, body), (204, b""))
        parts = [x.strip() for x in h["set-cookie"].split(";")]
        self.assertTrue(parts[0].startswith("factory_monitor=") and parts[0] != "factory_monitor=" + self.token, parts[0])
        self.assertEqual(parts[1:], ["HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=%d" % (90 * 86400)])
        self.assertEqual(h["cache-control"], "no-store")
        self.assertNotIn("location", h)

    def test_host_check_still_wins(self):
        good = json.dumps({"token": self.token}).encode()
        for host in ("evil.example", "evil.example:%d" % self.http.port, "localhost", "", None):
            st, h, _ = self.login_post(good, host=host)
            self.assertEqual(st, 421, repr(host))
            self.assertNotIn("set-cookie", h)
        self.signed_in()
        for host in ("evil.example", None):
            self.assertEqual(self.http.request("GET", "/api/snapshot", host=host)[0], 421)
            self.assertEqual(self.http.request("GET", "/events", host=host)[0], 421)
        st, _, _ = self.http.request("GET", "/api/snapshot", host="evil.example", auth=False)
        self.assertEqual(st, 421)   # no cookie and a bad Host: the Host answer comes first

    def test_login_get_is_not_a_login(self):
        self.assertEqual(self.http.request("GET", "/api/login", auth=False)[0], 401)
        self.signed_in()
        self.assertEqual(self.http.request("GET", "/api/login")[0], 404)


class WithCookie(AuthBase):
    def setUp(self):
        super().setUp()
        self.signed_in()

    def test_api_works_with_the_cookie(self):
        self.assertEqual(self.http.get_json("/api/snapshot")[0], 200)
        self.assertEqual(self.http.get_json("/api/data-stack")[0], 200)
        self.assertEqual(self.http.request("GET", "/api/mail/anything")[0], 404)
        self.assertEqual(self.http.request("GET", "/api/mail/anything", auth=False)[0], 401)

    def test_cookie_parsing_is_lenient_and_strict_about_the_value(self):
        c = self.http.cookie
        self.assertEqual(self.http.request("GET", "/api/snapshot", headers={"Cookie": "a=b; " + c + "; z=y"})[0], 200)
        self.assertEqual(self.http.request("GET", "/api/snapshot", headers={"Cookie": c.replace("=", '="') + '"'})[0], 200)
        for bad in ("factory_monitor=wrong", "factory_monitor=", "factory_monitor", "garbage", ";;;", "=", 'factory_monitor="',
                    "FACTORY_MONITOR=" + self.token, "x_factory_monitor=" + self.token, "factory_monitor=" + self.token + "x",
                    "factory_monitor=tökén", "\x01\x02=\x03", "a b c"):
            st, _, body = self.http.request("GET", "/api/snapshot", headers={"Cookie": bad})
            self.assertEqual(st, 401, repr(bad))
            self.assertEqual(json.loads(body), UNAUTHORIZED)
            self.assertEqual(self.http.request("GET", "/events", headers={"Cookie": bad})[0], 401, repr(bad))

    def test_sse_delivers_an_event_with_the_cookie(self):
        c = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        self.addCleanup(c.close)
        c.putrequest("GET", "/events", skip_host=True)
        c.putheader("Host", "localhost:%d" % self.http.port)
        c.putheader("Cookie", self.http.cookie)
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, r.getheader("Content-Type")), (200, "text/event-stream; charset=utf-8"))
        self.app.poll_once()
        names = set()
        for _ in range(30):
            line = r.fp.readline().decode("utf-8")
            if line.startswith("event: "):
                names.add(line[7:].strip())
            if {"usage", "data_stack", "sources"} <= names:
                break
        self.assertTrue({"usage", "data_stack", "sources"} <= names, names)

    def test_a_cookie_from_an_old_instance_is_refused_by_the_new_one(self):
        old_cookie = self.http.cookie
        app2 = self.t.app(clock=self.clock, token=None)    # a restart: a new App makes a new token
        self.assertNotEqual(app2.token, self.app.token)
        h2 = Http(app2, login=False)
        self.addCleanup(h2.close)
        for p in ("/api/snapshot", "/events", "/api/data-stack"):
            self.assertEqual(h2.request("GET", p, headers={"Cookie": old_cookie})[0], 401, p)
        self.assertEqual(h2.request("POST", "/api/login", auth=False, body=json.dumps({"token": self.token}).encode())[0], 401)
        h2.cookie = h2.login(app2.token)
        self.assertIsNotNone(h2.cookie)
        self.assertEqual(h2.request("GET", "/api/snapshot")[0], 200)

    def test_two_apps_never_share_a_token(self):
        toks = {collector.App(self.t.meter, status_argv=[]).token for _ in range(5)}
        self.assertEqual(len(toks), 5)
        self.assertTrue(all(len(t) >= 43 for t in toks))


class Secrecy(unittest.TestCase):
    def test_token_matches_never_raises(self):
        self.assertTrue(collector.token_matches("abc", "abc"))
        for given in (None, 5, b"abc", ["abc"], "", "ab", "abcd", "\ud800", "é"):
            self.assertFalse(collector.token_matches(given, "abc"), repr(given))
        self.assertFalse(collector.token_matches("", ""))

    def test_the_token_is_in_no_stderr_response_body_or_file(self):
        tok = secrets.token_urlsafe(32)
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        app = t.app(clock=Clock(), token=tok, static_dir=collector.DEFAULT_STATIC)
        ing = agent_ingest.IngestServer(app.fleet, t.sock)
        ing.start()
        self.addCleanup(ing.close)
        h = Http(app, ping_interval=0.3, login=False)
        self.addCleanup(h.close)
        err, out, bodies = io.StringIO(), io.StringIO(), []
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            good = json.dumps({"token": tok}).encode()
            for method, p, body, auth in (("GET", "/api/snapshot", b"", False), ("GET", "/events", b"", False),
                                          ("GET", "/", b"", False), ("GET", "/login", b"", False),
                                          ("GET", "/static/login.js", b"", False), ("POST", "/api/login", b"{", False),
                                          ("POST", "/api/login", b'{"token":"no"}', False), ("POST", "/api/login", good, False)):
                st, hd, data = h.request(method, p, body=body, auth=auth)
                bodies.append(data)
                if method == "POST" and body == good:
                    h.cookie = hd["set-cookie"].split(";", 1)[0]
            for p in ("/api/snapshot", "/api/data-stack", "/api/mail/x", "/nope", "/static/%2e%2e/x"):
                bodies.append(h.request("GET", p)[2])
            bodies.append(h.request("POST", "/api/login", body=b"x" * 3000, auth=False)[2])
            app.poll_once()
            post(t.sock, hello(), ev("tool", tool="Bash"))
        self.assertEqual(h.request("GET", "/api/snapshot")[0], 200, "the login worked")
        self.assertNotIn(tok, err.getvalue())
        self.assertNotIn(tok, out.getvalue())
        self.assertTrue(err.getvalue(), "request lines were logged (METHOD STATUS)")
        for b in bodies:
            self.assertNotIn(tok.encode(), b)
        self.assertEqual(scan_for(tok, t.root, REPO), [])

    def test_announce_prints_exactly_one_line_to_stdout(self):
        tok = secrets.token_urlsafe(32)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            collector.announce_login(8765, tok)
        self.assertEqual(out.getvalue(), "open http://localhost:8765/login#%s\n" % tok)
        self.assertEqual(err.getvalue(), "")

    def test_no_flag_or_env_var_sets_or_reveals_the_token(self):
        for a in collector.build_parser()._actions:
            self.assertFalse([o for o in a.option_strings if "token" in o.lower() or "secret" in o.lower() or "pass" in o.lower()], a.option_strings)
        with open(COLLECTOR_PY, encoding="utf-8") as f:
            src = f.read()
        self.assertEqual(sorted(set(re.findall(r"environ(?:\.get)?[\(\[]\s*[\"']([A-Za-z_]+)[\"']", src))), ["XDG_RUNTIME_DIR"])
        self.assertNotIn("getenv", src)


class RealProcess(unittest.TestCase):
    """The real collector.py as a subprocess: stdout has the login line exactly once, stderr and every file are clean."""

    def test_startup_prints_one_login_line_and_the_token_works(self):
        t = Tree()
        self.addCleanup(t.close)
        mail = os.path.join(t.root, "mail")
        os.mkdir(mail)
        t.write_meter()
        cmd = [sys.executable, COLLECTOR_PY, "--port", "0", "--config", t.factory_toml(), "--meter", t.meter,
               "--status-cmd", t.status, "--socket", t.sock, "--mail-dir", mail,
               "--history-db", os.path.join(t.root, "state", "history.sqlite3")]   # never the real ~/.local/state
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=t.root)
        killer = threading.Timer(30, p.kill)
        killer.start()
        self.addCleanup(killer.cancel)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        self.addCleanup(p.stderr.close)
        self.addCleanup(p.stdout.close)
        login = None
        lines = []
        while True:
            line = p.stdout.readline()
            if not line:
                break
            lines.append(line)
            if line.startswith("open "):
                login = line
                break
        self.assertIsNotNone(login, lines)
        m = re.fullmatch(r"open http://localhost:(\d+)/login#([A-Za-z0-9_-]{43})\n", login)
        self.assertIsNotNone(m, "the shape of the line")
        port, tok = int(m.group(1)), m.group(2)
        self.assertGreater(port, 0, "the real port, not the 0 that was asked for")
        with open("/proc/%d/cmdline" % p.pid, "rb") as f:
            self.assertNotIn(tok.encode(), f.read(), "not in the command line (ps)")
        with open("/proc/%d/environ" % p.pid, "rb") as f:
            self.assertNotIn(tok.encode(), f.read())
        h = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        h.request("GET", "/api/snapshot", headers={"Host": "localhost:%d" % port})
        r = h.getresponse(); r.read(); h.close()
        self.assertEqual(r.status, 401)
        h = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        h.request("POST", "/api/login", body=json.dumps({"token": tok}), headers={"Host": "localhost:%d" % port})
        r = h.getresponse(); r.read()
        cookie = r.getheader("Set-Cookie").split(";", 1)[0]
        h.close()
        self.assertEqual(r.status, 204)
        h = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        h.request("GET", "/api/snapshot", headers={"Host": "localhost:%d" % port, "Cookie": cookie})
        r = h.getresponse(); body = r.read(); h.close()
        self.assertEqual(r.status, 200)
        self.assertNotIn(tok.encode(), body)
        p.send_signal(signal.SIGTERM)
        rest = p.stdout.read()
        err = p.stderr.read()
        p.wait(timeout=15)
        out = "".join(lines) + rest
        self.assertEqual(len([x for x in out.split("\n") if x.startswith("open http://")]), 1)
        self.assertEqual(out.count(tok), 1, "the token appears once in stdout, in the login line")
        self.assertNotIn(tok, err)
        self.assertEqual(scan_for(tok, t.root, REPO), [])
        hist = os.path.join(t.root, "state", "history.sqlite3")
        self.assertEqual(oct(os.stat(hist).st_mode & 0o777), "0o600", "the history file is private")


if __name__ == "__main__":
    unittest.main()
