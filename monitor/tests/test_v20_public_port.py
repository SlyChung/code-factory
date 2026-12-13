"""V20 addendum (package 20), K1: the dashboard's private address may carry a port.

monitor.public_port (a whole number from 1 to 65535, default 443) is the HTTPS port Tailscale Serve answers on for
monitor.public_host. On 443 nothing changes: the collector answers `Host: <public_host>` and `<public_host>:443` and
allows the origin `https://<public_host>`. On any other port it answers only `Host: <public_host>:<public_port>` and
allows only `https://<public_host>:<public_port>`; the bare name and :443 are 421 (a request) and 403 (a write).
localhost on the collector's own port still works, and any other Host is still 421 (the DNS-rebinding guard).

What Serve sends upstream was read from Tailscale's own source (tailscale/tailscale@9579b9d, ipn/ipnlocal/serve.go):
the proxied request keeps the browser's Host (`r.Out.Host = r.In.Host`, lines 1028-1033), so on a non-443 port it
carries the port; `X-Forwarded-Host` is the same Host and `X-Forwarded-Proto: https` is set when the request came in
over TLS (`addProxyForwardedHeaders`, lines 1173-1177).

    cd monitor && python3 -m unittest discover -s tests -p 'test_v20_public_port.py'
"""
import contextlib
import io
import json
import os
import re
import socket
import unittest

from _collector_support import TOKEN, Tree, collector

from test_collector_devices import Base, PUBLIC
from test_v18_4_actions import FakePresence

PORT = 8766
HERE = os.path.dirname(os.path.abspath(__file__))
COLLECTOR = os.path.join(os.path.dirname(HERE), "collector", "collector.py")


def stream_head(port, host, cookie):
    """GET /events: the status line and headers only, then the stream is closed -> (status, {header: value})."""
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    try:
        s.sendall(("GET /events HTTP/1.1\r\nHost: %s\r\nCookie: %s\r\nAccept: text/event-stream\r\n\r\n"
                   % (host, cookie)).encode("ascii"))
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    finally:
        s.close()
    head = data.split(b"\r\n\r\n", 1)[0].decode("latin-1").split("\r\n")
    status = int(head[0].split()[1])
    return status, dict((k.strip().lower(), v.strip()) for k, v in (l.split(":", 1) for l in head[1:] if ":" in l))


class OnAPort(Base):
    """monitor.public_port = 8766."""

    def make(self, **kw):
        kw.setdefault("public_port", PORT)
        return super().make(**kw)

    def test_only_the_name_on_its_port_is_served(self):
        for host in ("%s:%d" % (PUBLIC, PORT), "%s:%d" % (PUBLIC.upper(), PORT), "localhost:%d" % self.http.port,
                     "127.0.0.1:%d" % self.http.port):
            self.assertEqual(self.http.request("GET", "/", host=host, auth=False)[0], 200, host)
        for host in (PUBLIC, PUBLIC + ":443", "%s:%d" % (PUBLIC, PORT + 1), "other.example-tailnet.invalid:%d" % PORT,
                     "evil.example:%d" % PORT, "x.%s:%d" % (PUBLIC, PORT), "localhost", "localhost:%d" % PORT):
            self.assertEqual(self.http.request("GET", "/", host=host, auth=False)[0], 421, host)

    def posts(self, origin):
        """Each write the dashboard makes, from a signed-in device through the public host and port -> {what: status}."""
        mail = os.path.join(self.t.root, "owner-mail")
        os.makedirs(mail, exist_ok=True)
        app = self.make(handled_enabled=True, mail_dir=mail, presence=FakePresence(),
                        actions_log=os.path.join(self.t.root, "actions.jsonl"),
                        reply_poke=lambda stem, path: "poked " + stem)
        http = self.serve(app)
        host = "%s:%d" % (PUBLIC, PORT)
        _, h, _ = self.login(http=http, host=host, headers={"X-Forwarded-Proto": "https"})
        cookie = self.cookie_of(h)
        out = {}
        for what, path, body in (("pair", "/api/devices/pair", b"{}"),
                                 ("revoke", "/api/devices/0123456789ab/revoke", b"{}"),
                                 ("handled", "/api/mail/nope/handled", b'{"handled": true}'),
                                 ("reply", "/api/mail/nope/reply", b'{"body": "x"}'),
                                 ("poke", "/api/poke", b'{"agent": "builders"}')):
            out[what] = http.request("POST", path, host=host, auth=False, body=body,
                                     headers={"Cookie": cookie, "Origin": origin, "X-Forwarded-Proto": "https"})[0]
        return out

    def test_a_write_from_the_name_on_its_port_is_accepted(self):
        self.assertEqual(self.posts("https://%s:%d" % (PUBLIC, PORT)),
                         {"pair": 200, "revoke": 404, "handled": 404, "reply": 404, "poke": 200})

    def test_a_write_from_the_bare_name_or_443_is_refused(self):
        for origin in ("https://" + PUBLIC, "https://%s:443" % PUBLIC, "http://%s:%d" % (PUBLIC, PORT),
                       "https://%s:%d" % (PUBLIC, PORT + 1)):
            got = self.posts(origin)
            self.assertEqual(got, dict.fromkeys(got, 403), origin)

    def test_login_through_the_port_is_secure_and_the_stream_answers_with_that_cookie(self):
        host = "%s:%d" % (PUBLIC, PORT)
        st, h, _ = self.login(host=host, headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": host})
        self.assertEqual(st, 204)
        self.assertIn("Secure", self.attrs(h))
        cookie = self.cookie_of(h)
        status, head = stream_head(self.http.port, host, cookie)
        self.assertEqual(status, 200)
        self.assertTrue(head["content-type"].startswith("text/event-stream"))
        # behind the proxy the stream names no address of its own: no redirect, no absolute URL, not even the host
        self.assertNotIn("location", head)
        for k, v in head.items():
            self.assertNotIn("://", v, k)
            self.assertNotIn(PUBLIC, v.lower(), k)
        self.assertEqual(stream_head(self.http.port, host, "nope=1")[0], 401)
        self.assertEqual(stream_head(self.http.port, PUBLIC, cookie)[0], 421)

    def test_x_forwarded_proto_from_the_bare_name_makes_nothing_secure(self):
        st, h, _ = self.login(headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(st, 204)
        self.assertNotIn("Secure", self.attrs(h))
        self.assertEqual(self.login(host=PUBLIC, headers={"X-Forwarded-Proto": "https"})[0], 421)

    def test_the_route_carries_the_public_port(self):
        _, h, _ = self.login()
        doc = json.loads(self.get(self.cookie_of(h), "/api/devices")[2])
        self.assertEqual(doc["route"], {"public_host": PUBLIC, "public_port": PORT, "port": self.http.port})
        self.assertNotIn(TOKEN, json.dumps(doc))


class On443(Base):
    """monitor.public_port = 443, said or left out: exactly as before (test_collector_devices' Hosts runs unchanged)."""

    def test_443_said_is_the_default(self):
        for kw in ({}, {"public_port": 443}):
            http = self.serve(self.make(**kw))
            for host in (PUBLIC, PUBLIC + ":443"):
                self.assertEqual(http.request("GET", "/", host=host, auth=False)[0], 200, (kw, host))
            self.assertEqual(http.request("GET", "/", host="%s:%d" % (PUBLIC, PORT), auth=False)[0], 421, kw)
            _, h, _ = self.login(http=http)
            cookie = self.cookie_of(h)
            for origin, want in (("https://" + PUBLIC, 200), ("https://%s:%d" % (PUBLIC, PORT), 403)):
                st = http.request("POST", "/api/devices/pair", host=PUBLIC, auth=False, body=b"{}",
                                  headers={"Cookie": cookie, "Origin": origin})[0]
                self.assertEqual(st, want, (kw, origin))
            doc = json.loads(self.get(cookie, "/api/devices", http=http)[2])
            self.assertEqual(doc["route"]["public_port"], 443)


class Settings(unittest.TestCase):
    """monitor.public_port: a whole number from 1 to 65535, 443 when left out, and only beside monitor.public_host."""

    def load(self, monitor=""):
        import factory_site
        t = Tree()
        self.addCleanup(t.close)
        path = t.factory_toml(extra="\n[monitor]\n" + monitor + "\n" if monitor else "")
        return factory_site.load_config(path), path

    def refused(self, monitor):
        import factory_config
        with self.assertRaises(factory_config.ConfigError) as e:
            self.load(monitor)
        return str(e.exception)

    def test_443_when_left_out(self):
        self.assertEqual(self.load()[0].monitor["public_port"], 443)
        self.assertEqual(self.load('public_host = "%s"' % PUBLIC)[0].monitor["public_port"], 443)

    def test_a_port_beside_the_host(self):
        for port in (1, 443, PORT, 65535):
            config = self.load('public_host = "%s"\npublic_port = %d' % (PUBLIC, port))[0]
            self.assertEqual(config.monitor["public_port"], port)

    def test_a_bad_port_is_refused_with_a_clear_line(self):
        for bad in ("0", "65536", "-1", '"8766"', "8766.0", "true"):
            with self.subTest(public_port=bad):
                line = self.refused('public_host = "%s"\npublic_port = %s' % (PUBLIC, bad))
                self.assertIn("monitor.public_port", line)
                self.assertTrue(re.search(r"1 to 65535|a number", line), line)
        self.assertIn("1 to 65535", self.refused('public_host = "%s"\npublic_port = 0' % PUBLIC))
        self.assertIn("1 to 65535", self.refused('public_host = "%s"\npublic_port = 65536' % PUBLIC))

    def test_a_port_without_a_host_is_refused_saying_so(self):
        for port in (PORT, 443):
            line = self.refused("public_port = %d" % port)
            self.assertIn("monitor.public_port", line)
            self.assertIn("monitor.public_host", line)

    def print_serve(self, monitor):
        _, path = self.load(monitor)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            collector.main(["--config", path, "--print-serve"])
        return out.getvalue()

    def test_print_serve_prints_the_public_port(self):
        self.assertEqual(self.print_serve('public_host = "%s"\nport = 8799\npublic_port = %d' % (PUBLIC, PORT)),
                         "%s 8799 %d\n" % (PUBLIC, PORT))
        self.assertEqual(self.print_serve('public_host = "%s"\nport = 8799' % PUBLIC), "%s 8799 443\n" % PUBLIC)
        self.assertEqual(self.print_serve("port = 8799"), "")


class TheReadme(unittest.TestCase):
    """K2: the README's phone section gives the Serve command and the address for the port in use, and says when to set
    a port, that Serve is tailnet-only and Funnel public (the kit's steps never use Funnel), and that the collector
    stays bound to 127.0.0.1."""

    def section(self):
        with open(os.path.join(os.path.dirname(HERE), "README.md"), encoding="utf-8") as h:
            text = h.read()
        return text.split("## On your phone", 1)[1].split("\n## ", 1)[0]

    def test_the_port_in_the_command_and_the_address(self):
        s = self.section()
        self.assertIn("`monitor.public_port`", s)
        self.assertIn("tailscale serve --bg --https=<public_port> http://127.0.0.1:<port>", s)
        self.assertIn("https://<public_host>:<public_port>/login", s)
        self.assertIn("tailscale serve --bg --https=443 http://127.0.0.1:<port>", s, "on 443, as today")
        self.assertIn("https://<public_host>/login", s, "on 443, as today")

    def test_the_three_sentences(self):
        s = " ".join(self.section().split())
        self.assertRegex(s, r"443 on that name is (already )?(used|taken) by something else")
        self.assertRegex(s, r"Serve [^.]*tailnet[^.]*only[^.]*Funnel[^.]*public")
        self.assertRegex(s, r"never use[s]? Funnel")
        self.assertRegex(s, r"collector stays bound to 127\.0\.0\.1")


class InstallAsApp(Base):
    """K3: the page can be installed as a browser app: a web manifest and its icon, served without the login cookie,
    linked from the page, standalone, its start URL relative; no service worker, no offline cache."""

    def make(self, **kw):
        kw.setdefault("static_dir", collector.DEFAULT_STATIC)
        kw.setdefault("public_port", PORT)
        return super().make(**kw)

    def test_the_manifest_is_served_without_the_cookie_parses_and_names_no_host(self):
        for host in ("default", "%s:%d" % (PUBLIC, PORT)):
            st, h, body = self.http.request("GET", "/static/manifest.json", host=host, auth=False)
            self.assertEqual(st, 200, host)
            self.assertTrue(h["content-type"].startswith("application/json"), h["content-type"])
            doc = json.loads(body)
            self.assertEqual(doc["display"], "standalone")
            self.assertTrue(doc["name"] and doc["short_name"])
            self.assertNotRegex(doc["start_url"], r"^[a-z][a-z0-9+.-]*:|^//", "relative, no scheme or host")
            text = body.decode("utf-8")
            self.assertNotIn("://", text)
            self.assertNotIn("localhost", text)
            self.assertNotIn("127.0.0.1", text)
            self.assertNotIn(PUBLIC, text)
            for icon in doc["icons"]:
                self.assertTrue(icon["src"].startswith("/static/"), icon)
                st, h, _ = self.http.request("GET", icon["src"], host=host, auth=False)
                self.assertEqual((st, h["content-type"].split(";")[0]), (200, icon["type"]), icon)

    def test_the_page_links_it_and_has_no_service_worker(self):
        st, _, body = self.http.request("GET", "/", auth=False)
        self.assertEqual(st, 200)
        self.assertIn(b'<link rel="manifest" href="/static/manifest.json">', body)
        for dirpath, _, files in os.walk(collector.DEFAULT_STATIC):
            for name in files:
                if name.endswith((".js", ".html", ".json")):
                    with open(os.path.join(dirpath, name), encoding="utf-8") as h:
                        self.assertNotIn("serviceWorker", h.read(), name)

    def test_nothing_under_api_or_events_opens_without_the_cookie(self):
        for host in ("default", "%s:%d" % (PUBLIC, PORT)):
            for path in ("/api/snapshot", "/api/devices", "/api/manifest.json", "/events", "/api/../static/manifest.json"):
                st = self.http.request("GET", path, host=host, auth=False,
                                       headers={"Accept": "text/event-stream"} if path == "/events" else None)[0]
                self.assertIn(st, (400, 401), (host, path))


class TheChangelog(unittest.TestCase):
    """The release text: v20's entry says the setting, its default, that 443 is unchanged, the one edit that undoes it,
    that nothing is required to upgrade, and, among what no hook enforces, that Serve or Funnel is the owner's."""

    def entry(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "CHANGELOG.md"), encoding="utf-8") as h:
            text = h.read()
        return text.split("\n## v20\n", 1)[1].split("\n## v19.6\n", 1)[0]

    def test_the_section_the_default_and_the_one_edit(self):
        e = self.entry()
        section = e.split("(the addendum of 2026-12-12, package 20)", 1)[1].split("\n### ", 1)[0]
        for needle in ("`monitor.public_port`", "443", "unchanged", "--https=<public_port>", "Funnel", "manifest",
                       "9579b9d", "serve.go"):
            self.assertIn(needle, section, needle)
        defaults = e.split("### Defaults one edit can undo, across the series", 1)[1].split("\n### ", 1)[0]
        self.assertRegex(" ".join(defaults.split()), r"`monitor\.public_port = 443`[^;]*remove the line")
        hooks = " ".join(e.split("### What no hook enforces", 1)[1].split("\n### ", 1)[0].split())
        self.assertRegex(hooks, r"Serve \(tailnet only\) or Funnel \(public\)[^.]*owner's")
        upgrading = " ".join(e.split("### Upgrading, for a factory on v18 or on v19.0", 1)[1].split("\n## v19.7\n", 1)[0]
                             .split())     # package 21 (I-3): in v20's list, not in v19.7's entry
        self.assertRegex(upgrading, r"dashboard's port[^.]*: nothing required")
        for needle in ("`monitor.public_host`", "`monitor.public_port`", "restart the monitor", "Add a device"):
            self.assertIn(needle, upgrading, needle)


class NothingPublic(unittest.TestCase):
    """Check before sending: no code path binds anything but monitor.bind, and the kit never runs tailscale."""

    def test_the_only_listening_address_is_monitor_bind(self):
        with open(COLLECTOR) as h:
            src = h.read()
        self.assertEqual(re.findall(r"\bServer\(\(([^)]*)\)", src), ["host, port"])
        self.assertEqual(re.findall(r"^\s*host = mon\b.*$", src, re.M), ['    host = mon.get("bind") or HOST'])
        self.assertEqual(collector.HOST, "127.0.0.1")
        self.assertNotIn(".bind((", src)
        self.assertNotIn("public_host", src.split("srv = Server(", 1)[1].split("\n", 1)[0])

    def test_no_monitor_code_runs_tailscale(self):
        root = os.path.dirname(HERE)
        for sub in ("collector", "tools", "static", "mod"):
            for dirpath, dirs, files in os.walk(os.path.join(root, sub)):
                dirs[:] = [d for d in dirs if d not in ("node_modules", "test", "tests")]
                for name in files:
                    if not name.endswith((".py", ".sh", ".js")):
                        continue
                    with open(os.path.join(dirpath, name), encoding="utf-8") as h:
                        for n, line in enumerate(h, 1):
                            if "tailscale" not in line.lower():
                                continue
                            code = line.split("#", 1)[0] if name.endswith((".py", ".sh")) else line.split("//", 1)[0]
                            # only ever words to print: inside a string, never a command, a subprocess or an exec
                            self.assertNotRegex(code, r"subprocess|os\.system|execv?p?|spawn|^\s*tailscale\b",
                                                "%s:%d" % (name, n))


if __name__ == "__main__":
    unittest.main()
