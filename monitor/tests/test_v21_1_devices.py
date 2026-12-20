"""v21.1 (K2): remembered devices survive a restart.

A record the collector cannot read is never taken for an empty one: it keeps the devices it had, writes nothing over
the file, and Health says the record could not be read. A device let in while the record cannot be read lasts until
the record reads again, and is written then. The login cookie is found whatever other cookies the browser sends for the
host: Python's SimpleCookie stops at the first cookie it cannot parse (a quote or a space in another app's value) and
drops every cookie after it, the monitor's own included, so a remembered browser was asked to unlock again.

    python3 -m unittest discover -s tests -p 'test_v21_1_devices.py'
"""
import json
import os
import unittest

from _collector_support import Clock, Http, Tree, collector, TOKEN

import devices as D


def two(path, clock):
    """A record holding two devices -> (record, [secret, secret])."""
    store = D.Devices(path, clock=clock)
    a, _ = store.add("the desk", 90)
    b, _ = store.add("Safari on iPhone", "never")
    return store, [a, b]


class Record(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()
        self.file = os.path.join(self.t.root, "tools", "monitor", "devices.json")
        _, self.secrets = two(self.file, self.clock)
        with open(self.file, "rb") as h:
            self.before = h.read()

    def names(self):
        with open(self.file) as h:
            return [d["name"] for d in json.load(h)["devices"]]

    def test_a_half_written_record_then_a_login_keeps_the_old_devices_in_the_file(self):
        with open(self.file, "wb") as h:
            h.write(self.before[:len(self.before) // 2])            # half written
        half = open(self.file, "rb").read()
        store = D.Devices(self.file, clock=self.clock)
        store.add("the laptop", 90)
        self.assertEqual(open(self.file, "rb").read(), half, "nothing is written over a record that cannot be read")
        with open(self.file, "wb") as h:
            h.write(self.before)                                    # the owner puts the record right
        self.clock.t += 1
        self.assertEqual(sorted(d["name"] for d in store.listing()), ["Safari on iPhone", "the desk", "the laptop"])
        self.assertEqual(sorted(self.names()), ["Safari on iPhone", "the desk", "the laptop"],
                         "the device let in meanwhile is written once the record reads again")

    def test_an_unreadable_record_keeps_what_the_collector_had(self):
        store = D.Devices(self.file, clock=self.clock)
        self.assertIsNotNone(store.check(self.secrets[0]))
        os.chmod(self.file, 0o000)
        self.addCleanup(os.chmod, self.file, 0o600)
        if os.access(self.file, os.R_OK):
            self.skipTest("running as root: a file of mode 000 is still readable")
        os.utime(self.file, (self.clock.t + 5, self.clock.t + 5))    # the record changed on disk
        self.assertIsNotNone(store.check(self.secrets[0]), "the devices it had still let in")
        self.assertIsNotNone(store.check(self.secrets[1]))
        store.add("the laptop", 90)
        os.chmod(self.file, 0o600)
        self.assertEqual(open(self.file, "rb").read(), self.before)

    def test_a_record_that_is_not_a_record_of_devices_is_not_an_empty_one(self):
        for text in ("[]", '{"devices": 3}', "null", '"x"'):
            with open(self.file, "w") as h:
                h.write(text)
            store = D.Devices(self.file, clock=self.clock)
            store.add("the laptop", 90)
            self.assertEqual(open(self.file).read(), text, text)
            self.assertFalse(store.status()["ok"], text)

    def test_the_status_says_why_and_a_missing_record_is_simply_none(self):
        store = D.Devices(self.file, clock=self.clock)
        self.assertEqual(store.status(), {"ok": True, "why": None})
        with open(self.file, "w") as h:
            h.write("{")
        self.clock.t += 1
        os.utime(self.file, (self.clock.t, self.clock.t))
        store.listing()
        st = store.status()
        self.assertFalse(st["ok"])
        self.assertIn("could not be read", st["why"])
        self.assertNotIn("hash", st["why"])
        os.remove(self.file)
        fresh = D.Devices(self.file, clock=self.clock)
        self.assertEqual((fresh.listing(), fresh.status()["ok"]), ([], True), "no file yet: no devices, nothing wrong")


class ReviewOne(unittest.TestCase):
    """The first review of v21.1: a revoke or a lifetime change while the record cannot be read is refused (it would
    be lost when the record reads again, letting a revoked phone back in), and a record put right by a chmod alone
    (no new mtime or size) is read again."""

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()
        self.file = os.path.join(self.t.root, "tools", "monitor", "devices.json")
        _, self.secrets = two(self.file, self.clock)

    def broken(self, store):
        with open(self.file, "rb") as h:
            good = h.read()
        with open(self.file, "w") as h:
            h.write("{")
        self.clock.t += 1
        os.utime(self.file, (self.clock.t, self.clock.t))
        self.assertFalse(store.status()["ok"])
        return good

    def test_a_revoke_while_the_record_cannot_be_read_is_refused(self):
        store = D.Devices(self.file, clock=self.clock)
        [desk] = [d for d in store.listing() if d["name"] == "the desk"]
        good = self.broken(store)
        with self.assertRaises(D.Unreadable):
            store.revoke(desk["id"])
        with self.assertRaises(D.Unreadable):
            store.set_lifetime(desk["id"], 30)
        with open(self.file, "wb") as h:
            h.write(good)
        self.clock.t += 1
        self.assertEqual(len(store.listing()), 2)

    def test_a_record_put_right_by_a_chmod_alone_is_read_again(self):
        store = D.Devices(self.file, clock=self.clock)
        st = os.stat(self.file)
        os.chmod(self.file, 0o000)
        self.addCleanup(os.chmod, self.file, 0o600)
        if os.access(self.file, os.R_OK):
            self.skipTest("running as root: a file of mode 000 is still readable")
        os.utime(self.file, ns=(st.st_atime_ns, st.st_mtime_ns + 1))
        self.assertFalse(store.status()["ok"])
        os.chmod(self.file, 0o600)                     # mtime and size as they were
        self.assertTrue(store.status()["ok"])
        store.add("the laptop", 90)
        with open(self.file) as h:
            self.assertEqual(len(json.load(h)["devices"]), 3)


class Collector(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.clock = Clock()
        self.file = os.path.join(self.t.root, "tools", "monitor", "devices.json")

    def serve(self, app):
        h = Http(app, login=False)
        self.addCleanup(h.close)
        return h

    def app(self):
        return self.t.app(clock=self.clock, devices_path=self.file, token=None)

    def login(self, http):
        st, h, _ = http.request("POST", "/api/login", auth=False, body=json.dumps({"token": http.srv.app.token}).encode())
        self.assertEqual(st, 204)
        return h["set-cookie"].split(";", 1)[0]

    def test_two_devices_a_stop_and_a_start_both_let_in(self):
        http = self.serve(self.app())
        desk, phone = self.login(http), self.login(http)
        http.close()
        again = self.serve(self.app())                 # a new App, a new token, the same record
        for cookie in (desk, phone):
            self.assertEqual(again.request("GET", "/api/snapshot", auth=False, headers={"Cookie": cookie})[0], 200)

    def test_the_cookie_is_found_behind_another_app_s_cookie_it_cannot_parse(self):
        http = self.serve(self.app())
        cookie = self.login(http)
        for other in ('session={"user":"x"}', "pref=a b", "k=v\\x", "other=1"):
            for header in ("%s; %s" % (other, cookie), "%s; %s" % (cookie, other)):
                st = http.request("GET", "/api/snapshot", auth=False, headers={"Cookie": header})[0]
                self.assertEqual(st, 200, header)

    def test_a_wrong_cookie_beside_the_right_one_still_lets_in(self):
        http = self.serve(self.app())
        cookie = self.login(http)
        name = cookie.split("=", 1)[0]
        header = "%s=not-a-device; %s" % (name, cookie)     # a stale cookie of the same name on another path
        self.assertEqual(http.request("GET", "/api/snapshot", auth=False, headers={"Cookie": header})[0], 200)

    def test_a_revoke_from_health_while_the_record_cannot_be_read_answers_409_and_why(self):
        http = self.serve(self.app())
        cookie = self.login(http)
        doc = json.loads(http.request("GET", "/api/devices", auth=False, headers={"Cookie": cookie})[2])
        with open(self.file, "w") as h:
            h.write("{")
        self.clock.t += 1
        os.utime(self.file, (self.clock.t, self.clock.t))
        st, _, body = http.request("POST", "/api/devices/%s/revoke" % doc["devices"][0]["id"], auth=False,
                                   headers={"Cookie": cookie}, body=b"{}")
        self.assertEqual(st, 409, body)
        self.assertIn("could not be read", json.loads(body)["error"])

    def test_health_s_devices_say_the_record_could_not_be_read(self):
        http = self.serve(self.app())
        cookie = self.login(http)
        with open(self.file, "w") as h:
            h.write("{")
        self.clock.t += 1
        os.utime(self.file, (self.clock.t, self.clock.t))
        st, _, body = http.request("GET", "/api/devices", auth=False, headers={"Cookie": cookie})
        self.assertEqual(st, 200)
        doc = json.loads(body)
        self.assertFalse(doc["record"]["ok"])
        self.assertIn("could not be read", doc["record"]["why"])
        self.assertEqual(len(doc["devices"]), 1, "the device it had")
        self.assertNotIn(TOKEN, body.decode())


if __name__ == "__main__":
    unittest.main()
