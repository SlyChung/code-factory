"""v16.4: the monitor on the owner's phone, at a fixed private address, remembered per device.

monitor.public_host (unset by default) is one more Host the collector answers, and its https Origin; a cookie set on a
request that came through it (X-Forwarded-Proto: https, believed only there) is Secure. A login makes a device: a
random secret in the cookie, its SHA-256 in <tools_dir>/monitor/devices.json (0600), with a name, a lifetime of its own
(30, 90 or 365 days, or never) and when it was made and last seen; a restart reads the file. A pairing code (8
characters, Crockford base32, 5 minutes, one use, void after 5 wrong tries) logs a phone in without the token; over 20
wrong tries a minute, every login answers 429 for a minute. Revoking takes effect on the next request.
"""
import hashlib
import json
import os
import stat
import unittest

from _collector_support import TOKEN, Clock, Http, Tree, collector

PUBLIC = "monitor.example-tailnet.invalid"
DAY = 86400
CROCKFORD = set("0123456789ABCDEFGHJKMNPQRSTVWXYZ")


class Base(unittest.TestCase):
    public_host = PUBLIC

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.clock = Clock()
        self.file = os.path.join(self.t.root, "tools", "monitor", "devices.json")
        self.app = self.make()
        self.http = self.serve(self.app)

    def make(self, **kw):
        kw.setdefault("devices_path", self.file)
        kw.setdefault("public_host", self.public_host)
        return self.t.app(clock=self.clock, **kw)

    def serve(self, app):
        h = Http(app, login=False)
        self.addCleanup(h.close)
        return h

    def login(self, http=None, host="default", headers=None, **doc):
        if "code" not in doc:
            doc.setdefault("token", TOKEN)
        return (http or self.http).request("POST", "/api/login", auth=False, host=host, headers=headers,
                                           body=json.dumps(doc).encode("utf-8"))

    def cookie_of(self, h):
        return h["set-cookie"].split(";", 1)[0]

    def attrs(self, h):
        return [x.strip() for x in h["set-cookie"].split(";")[1:]]

    def get(self, cookie, path="/api/snapshot", http=None, host="default"):
        return (http or self.http).request("GET", path, host=host, headers={"Cookie": cookie}, auth=False)

    def stored(self):
        with open(self.file) as h:
            return json.load(h)["devices"]


class Hosts(Base):
    def test_the_public_host_passes_and_any_other_still_gets_421(self):
        for host in (PUBLIC, PUBLIC + ":443", PUBLIC.upper(), "localhost:%d" % self.http.port):
            self.assertEqual(self.http.request("GET", "/", host=host, auth=False)[0], 200, host)
        for host in ("evil.example", PUBLIC + ":8443", "x." + PUBLIC, PUBLIC + ".evil.example", "localhost"):
            self.assertEqual(self.http.request("GET", "/", host=host, auth=False)[0], 421, host)

    def test_a_cookie_through_the_public_host_is_secure(self):
        st, h, _ = self.login(host=PUBLIC, headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(st, 204)
        self.assertIn("Secure", self.attrs(h))

    def test_x_forwarded_proto_from_a_localhost_request_is_ignored(self):
        st, h, _ = self.login(headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(st, 204)
        self.assertNotIn("Secure", self.attrs(h))

    def test_the_handled_route_takes_the_public_origin(self):
        app = self.make(handled_enabled=True)
        http = self.serve(app)
        _, h, _ = self.login(http=http)
        cookie = self.cookie_of(h)
        for origin, want in (("https://" + PUBLIC, 404), ("http://" + PUBLIC, 403), ("https://evil.example", 403)):
            st, _, _ = http.request("POST", "/api/mail/nope/handled", host=PUBLIC, auth=False,
                                    headers={"Cookie": cookie, "Origin": origin}, body=b'{"handled": true}')
            self.assertEqual(st, want, origin)


class Unset(Base):
    public_host = None

    def test_with_no_public_host_it_answers_localhost_only_as_before(self):
        self.assertEqual(self.http.request("GET", "/", host=PUBLIC, auth=False)[0], 421)
        st, h, _ = self.login(headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(st, 204)
        self.assertNotIn("Secure", self.attrs(h))


class Devices(Base):
    def test_a_login_makes_a_device_and_the_token_is_never_the_cookie(self):
        st, h, _ = self.login(name="the desk")
        self.assertEqual(st, 204)
        cookie = self.cookie_of(h)
        secret = cookie.split("=", 1)[1]
        self.assertNotEqual(secret, TOKEN)
        self.assertGreaterEqual(len(secret), 43)
        self.assertEqual(self.attrs(h), ["HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=%d" % (90 * DAY)])
        self.assertEqual(self.get(cookie)[0], 200)
        [d] = self.stored()
        self.assertEqual(d["hash"], hashlib.sha256(secret.encode()).hexdigest())
        self.assertNotIn(secret, open(self.file).read())
        self.assertEqual((d["name"], d["made"], d["seen"], d["expires"]), ("the desk", self.clock.t, self.clock.t,
                                                                           self.clock.t + 90 * DAY))
        self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)

    def test_the_name_defaults_to_the_browser_s_family_cut_to_40(self):
        self.login(headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit Safari"})
        self.assertEqual(self.stored()[0]["name"], "Safari on iPhone")
        self.login(name="x" * 60)
        self.assertEqual(len(self.stored()[1]["name"]), 40)

    def test_a_device_survives_a_restart(self):
        _, h, _ = self.login()
        cookie = self.cookie_of(h)
        app2 = self.make(token=None)              # a restart: a new App, a new token, the same file
        self.assertEqual(self.get(cookie, http=self.serve(app2))[0], 200)

    def test_never_survives_a_restart_with_no_expiry_and_its_cookie_is_refreshed(self):
        _, h, _ = self.login(days="never")
        self.assertIn("Max-Age=%d" % (400 * DAY), self.attrs(h))
        cookie = self.cookie_of(h)
        self.assertIsNone(self.stored()[0]["expires"])
        self.clock.t += 3000 * DAY
        http2 = self.serve(self.make(token=None))
        st, h2, _ = self.get(cookie, http=http2)
        self.assertEqual(st, 200)
        self.assertEqual(self.cookie_of(h2), cookie, "the same device")
        self.assertIn("Max-Age=%d" % (400 * DAY), self.attrs(h2), "refreshed on a visit")
        self.assertEqual(self.stored()[0]["seen"], self.clock.t)

    def test_an_expired_device_is_refused_and_dropped(self):
        _, h, _ = self.login(days=30)
        cookie = self.cookie_of(h)
        self.clock.t += 31 * DAY
        self.assertEqual(self.get(cookie)[0], 401)
        self.assertEqual(self.stored(), [])

    def test_a_restart_drops_an_expired_device(self):
        self.login(days=30)
        self.clock.t += 31 * DAY
        self.make(token=None)
        self.assertEqual(self.stored(), [])

    def test_v17_11_the_devices_doc_carries_the_phone_route_and_no_secret(self):
        # v17.11 (K5): Health's Devices panel explains the phone route from monitor.public_host and the port
        _, h, _ = self.login(days=30)
        cookie = self.cookie_of(h)
        doc = json.loads(self.get(cookie, "/api/devices")[2])
        self.assertEqual(set(doc["route"]), {"public_host", "public_port", "port"})       # V20 addendum (package 20, K1)
        self.assertIsInstance(doc["route"]["port"], int)
        self.assertNotIn(TOKEN, json.dumps(doc))

    def test_changing_a_lifetime_takes_effect_on_the_next_request(self):
        _, h, _ = self.login(days=30)
        cookie = self.cookie_of(h)
        st, _, body = self.get(cookie, "/api/devices")
        [d] = json.loads(body)["devices"]
        self.assertTrue(d["this"])
        st, _, _ = self.http.request("POST", "/api/devices/%s/lifetime" % d["id"], auth=False,
                                     headers={"Cookie": cookie}, body=b'{"days": "never"}')
        self.assertEqual(st, 204)
        self.clock.t += 1000 * DAY
        self.assertEqual(self.get(cookie)[0], 200)
        self.http.request("POST", "/api/devices/%s/lifetime" % d["id"], auth=False, headers={"Cookie": cookie},
                          body=b'{"days": 30}')
        self.clock.t += 31 * DAY
        self.assertEqual(self.get(cookie)[0], 401)

    def test_a_revoked_device_gets_401_on_its_next_request(self):
        _, h, _ = self.login(name="phone")
        phone = self.cookie_of(h)
        _, h, _ = self.login(name="desk")
        desk = self.cookie_of(h)
        devices = json.loads(self.get(desk, "/api/devices")[2])["devices"]
        self.assertEqual([(d["name"], d["this"]) for d in devices], [("phone", False), ("desk", True)])
        st, _, _ = self.http.request("POST", "/api/devices/%s/revoke" % devices[0]["id"], auth=False,
                                     headers={"Cookie": desk}, body=b"{}")
        self.assertEqual(st, 204)
        self.assertEqual(self.get(phone)[0], 401)
        self.assertEqual(self.get(desk)[0], 200)

    def test_a_revoke_in_the_file_reaches_the_running_monitor(self):
        _, h, _ = self.login()
        cookie = self.cookie_of(h)
        with open(self.file, "w") as f:                 # as `factory monitor devices --revoke` edits it
            json.dump({"devices": []}, f)
        self.assertEqual(self.get(cookie)[0], 401)

    def test_the_start_up_token_still_logs_in(self):
        self.assertEqual(self.login()[0], 204)
        self.assertEqual(self.login(token="wrong")[0], 401)

    def test_a_lifetime_that_is_not_offered_is_refused(self):
        for days in (0, 7, 3651, "forever", True, None):
            self.assertEqual(self.login(token=TOKEN, days=days)[0], 400, days)

    def test_the_file_is_never_served(self):
        _, h, _ = self.login()
        cookie = self.cookie_of(h)
        for path in ("/devices.json", "/static/devices.json", "/static/../../tools/monitor/devices.json",
                     "/api/devices.json"):
            st, _, body = self.get(cookie, path)
            self.assertIn(st, (400, 404), path)
            self.assertNotIn(self.stored()[0]["hash"].encode(), body)
        self.assertNotIn(b"hash", self.get(cookie, "/api/devices")[2])

    def test_the_kit_default_is_90_days_and_a_factory_may_say_never(self):
        app = self.make(device_days="never")
        _, h, _ = self.login(http=self.serve(app))
        self.assertIn("Max-Age=%d" % (400 * DAY), self.attrs(h))


class Pairing(Base):
    def setUp(self):
        super().setUp()
        _, h, _ = self.login(name="desk")
        self.desk = self.cookie_of(h)

    def code(self):
        st, _, body = self.http.request("POST", "/api/devices/pair", auth=False, headers={"Cookie": self.desk}, body=b"{}")
        self.assertEqual(st, 200)
        doc = json.loads(body)
        self.assertEqual(len(doc["code"]), 8)
        self.assertTrue(set(doc["code"]) <= CROCKFORD, doc["code"])
        self.assertEqual(doc["expires"], self.clock.t + 300)
        return doc["code"]

    def test_a_code_logs_a_phone_in_once(self):
        code = self.code()
        st, h, _ = self.login(code=code.lower(), name="phone")
        self.assertEqual(st, 204)
        self.assertEqual(self.get(self.cookie_of(h))[0], 200)
        self.assertEqual(self.login(code=code)[0], 401, "used once")

    def test_a_code_expires_after_5_minutes(self):
        code = self.code()
        self.clock.t += 301
        self.assertEqual(self.login(code=code)[0], 401)

    def test_a_code_is_void_after_5_wrong_tries(self):
        code = self.code()
        for _ in range(5):
            self.assertEqual(self.login(code="ZZZZZZZZ")[0], 401)
        self.assertEqual(self.login(code=code)[0], 401)

    def test_a_code_carries_the_lifetime_chosen_on_the_desktop(self):
        st, _, body = self.http.request("POST", "/api/devices/pair", auth=False, headers={"Cookie": self.desk},
                                        body=b'{"days": "never"}')
        code = json.loads(body)["code"]
        _, h, _ = self.login(code=code, name="phone")
        self.assertIn("Max-Age=%d" % (400 * DAY), self.attrs(h))
        self.assertIsNone(self.stored()[1]["expires"])

    def test_the_login_page_reads_the_lifetimes_and_the_default(self):
        st, _, body = self.http.request("GET", "/api/login-options", auth=False)
        self.assertEqual((st, json.loads(body)), (200, {"lifetimes": [30, 90, 365, "never"], "device_days": 90}))

    def test_a_code_needs_a_logged_in_device(self):
        self.assertEqual(self.http.request("POST", "/api/devices/pair", auth=False, body=b"{}")[0], 401)

    def test_over_20_wrong_tries_a_minute_every_login_answers_429_for_a_minute(self):
        for i in range(20):
            self.assertEqual(self.login(token="wrong-%d" % i)[0], 401)
        self.assertEqual(self.login(token="wrong")[0], 429)
        self.assertEqual(self.login()[0], 429, "even the right token, for a minute")
        self.clock.t += 61
        self.assertEqual(self.login()[0], 204)


if __name__ == "__main__":
    unittest.main()


class Settings(unittest.TestCase):
    """monitor.public_host (unset) and monitor.device_days (90; a whole number from 1 to 3650, or "never")."""

    def load(self, monitor=""):
        import factory_site
        t = Tree()
        self.addCleanup(t.close)
        path = t.factory_toml(extra="\n[monitor]\n" + monitor + "\n" if monitor else "")
        return factory_site.load_config(path), t

    def test_the_defaults(self):
        config, t = self.load()
        self.assertEqual((config.monitor["public_host"], config.monitor["device_days"]), (None, 90))
        self.assertEqual(collector.devices_path(config), os.path.join(t.root, "_tools", "monitor", "devices.json"))

    def test_device_days_is_validated(self):
        import factory_config
        for bad in ("0", "3651", '"forever"', "true", "1.5", '"90"'):
            with self.subTest(device_days=bad):
                with self.assertRaises(factory_config.ConfigError):
                    self.load("device_days = %s" % bad)
        for good, want in (('"never"', "never"), ("1", 1), ("3650", 3650), ("30", 30)):
            self.assertEqual(self.load("device_days = %s" % good)[0].monitor["device_days"], want)

    def test_public_host_is_a_host_name(self):
        import factory_config
        self.assertEqual(self.load('public_host = "%s"' % PUBLIC)[0].monitor["public_host"], PUBLIC)
        for bad in ('"https://%s"' % PUBLIC, '"%s:443"' % PUBLIC, '"%s/x"' % PUBLIC, '""', "3"):
            with self.subTest(public_host=bad):
                with self.assertRaises(factory_config.ConfigError):
                    self.load("public_host = %s" % bad)
