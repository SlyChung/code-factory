"""v21.1 (K1, K3): a front door the monitor trusts.

The owner's sign-in proxy (the front door) signs him in with a security key and passes the monitor two headers: a
secret only it and the monitor know (monitor.front_door_secret_header, its value in monitor.front_door_secret_file,
mode 0600, the owner's) and the user who signed in (monitor.front_door_user_header). A request is signed in when it
carries the secret, compared in constant time, and its user header names a user on monitor.front_door_users: both,
on every request. Off unless the list is set; off (fail closed) with no file, a file anyone else can read, an empty or
short secret, and Health says why. A user header with no secret, or a wrong one, is any unsigned request and counts as
a wrong try. The host check, the origin check on every write and the limit on wrong tries stay.

    python3 -m unittest discover -s tests -p 'test_v21_1_front_door.py'
"""
import json
import os
import unittest

from _collector_support import Clock, Http, Tree, collector, TOKEN

import front_door as F

PUBLIC = "monitor.example-tailnet.invalid"
SECRET = "front-door-secret-NOT-REAL-0123456789abcdefghijklmnop"
USER_H, SECRET_H = "X-Forwarded-User", "X-Factory-Front-Door"


class Base(unittest.TestCase):
    users = ("owner@example.invalid",)

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.clock = Clock()
        self.folder = os.path.join(self.t.root, "tools", "monitor")
        os.makedirs(self.folder, mode=0o700)
        self.key = os.path.join(self.folder, "front-door.key")
        self.write(SECRET)
        self.app = self.make()
        self.http = self.serve(self.app)

    def write(self, text, mode=0o600):
        with open(self.key, "w") as h:
            h.write(text + "\n")
        os.chmod(self.key, mode)

    def make(self, users=None, **kw):
        door = F.FrontDoor(self.key, self.users if users is None else users, USER_H, SECRET_H)
        kw.setdefault("devices_path", os.path.join(self.folder, "devices.json"))
        return self.t.app(clock=self.clock, public_host=PUBLIC, front_door=door, **kw)

    def serve(self, app):
        h = Http(app, login=False)
        self.addCleanup(h.close)
        return h

    def get(self, path="/api/snapshot", secret=SECRET, user="owner@example.invalid", host=PUBLIC, http=None,
            extra=None):
        headers = dict(extra or {})
        if secret is not None:
            headers[SECRET_H] = secret
        if user is not None:
            headers[USER_H] = user
        return (http or self.http).request("GET", path, host=host, headers=headers, auth=False)

    def post(self, path, body, origin="https://" + PUBLIC, http=None):
        headers = {SECRET_H: SECRET, USER_H: "owner@example.invalid"}
        if origin is not None:
            headers["Origin"] = origin
        return (http or self.http).request("POST", path, host=PUBLIC, headers=headers, auth=False, body=body)


class SignedIn(Base):
    def test_the_secret_and_a_listed_user_are_in_with_no_token_and_no_code(self):
        self.assertEqual(self.get()[0], 200)
        self.assertEqual(self.get("/api/devices")[0], 200)
        self.assertEqual(self.get(host="localhost:%d" % self.http.port)[0], 200, "on the local address too")

    def test_the_user_alone_is_out(self):
        self.assertEqual(self.get(secret=None)[0], 401)

    def test_the_secret_alone_is_out(self):
        self.assertEqual(self.get(user=None)[0], 401)

    def test_the_secret_with_an_unlisted_user_is_out(self):
        for user in ("someone@example.invalid", "", " owner@example.invalid x", "OWNER@example.invalid"):
            self.assertEqual(self.get(user=user)[0], 401, user)

    def test_a_wrong_secret_is_out(self):
        for secret in (SECRET[:-1], SECRET + "x", "", "x" * len(SECRET)):
            self.assertEqual(self.get(secret=secret)[0], 401, secret)

    def test_two_secret_headers_are_out(self):
        import http.client
        for twice in ((SECRET_H, SECRET), (USER_H, "owner@example.invalid")):
            c = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
            c.putrequest("GET", "/api/snapshot", skip_host=True, skip_accept_encoding=True)
            for k, v in (("Host", PUBLIC), (SECRET_H, SECRET), (USER_H, "owner@example.invalid"), twice):
                c.putheader(k, v)
            c.endheaders()
            r = c.getresponse()
            r.read()
            c.close()
            self.assertEqual(r.status, 401, twice[0])

    def test_the_host_check_stays(self):
        self.assertEqual(self.get(host="evil.example")[0], 421)

    def test_a_wrong_secret_counts_toward_the_lock(self):
        for _ in range(19):
            self.assertEqual(self.get(secret="wrong-" + "x" * 40)[0], 401)
        self.assertEqual(self.get(user=None, secret="y" * 40)[0], 401)       # the 20th: a secret with no user
        st, _, _ = self.http.request("POST", "/api/login", auth=False, body=json.dumps({"token": TOKEN}).encode())
        self.assertEqual(st, 429, "the logins are locked as by 20 wrong tokens")
        # the first review of v21.1: the lock is for guessable tokens and codes; a process sending wrong headers must
        # not shut the owner's front door
        self.assertEqual(self.get()[0], 200, "while locked the right secret and a listed user still come in")
        self.assertEqual(self.get(secret="z" * 40)[0], 401)

    def test_a_user_header_with_no_secret_counts_toward_the_lock(self):
        for _ in range(20):
            self.get(secret=None)
        st, _, _ = self.http.request("POST", "/api/login", auth=False, body=json.dumps({"token": TOKEN}).encode())
        self.assertEqual(st, 429)

    def test_a_new_secret_ends_the_old_at_the_next_request(self):
        self.assertEqual(self.get()[0], 200)
        new = "a-new-front-door-secret-NOT-REAL-zyxwvutsrqponmlkjihg"
        self.write(new)
        self.assertEqual(self.get()[0], 401)
        self.assertEqual(self.get(secret=new)[0], 200)

    def test_the_token_and_devices_still_work_beside_it(self):
        st, h, _ = self.http.request("POST", "/api/login", auth=False, body=json.dumps({"token": TOKEN}).encode())
        self.assertEqual(st, 204)
        cookie = h["set-cookie"].split(";", 1)[0]
        self.assertEqual(self.http.request("GET", "/api/snapshot", auth=False, headers={"Cookie": cookie})[0], 200)


class Writes(Base):
    def test_a_write_from_the_public_origin_is_taken(self):
        st, _, body = self.post("/api/devices/pair", b"{}")
        self.assertEqual(st, 200, body)

    def test_a_write_from_another_origin_is_refused_as_now(self):
        self.assertEqual(self.post("/api/devices/pair", b"{}", origin="https://evil.example")[0], 403)

    def test_a_front_door_write_with_no_origin_is_refused(self):
        # a browser sends Origin on every POST; the proxy adds the secret to whatever reaches it
        self.assertEqual(self.post("/api/devices/pair", b"{}", origin=None)[0], 403)


class ReviewOneWrites(Base):
    def test_a_reply_through_the_front_door_is_not_refused_as_unsigned(self):
        mail = os.path.join(self.t.root, "mail", "owner")
        os.makedirs(mail)
        app = self.make(handled_enabled=True, mail_dir=mail)
        http = self.serve(app)
        st, _, body = self.post("/api/mail/nope.md/reply", json.dumps({"body": "x"}).encode(), http=http)
        self.assertNotIn(st, (401, 403), body)


class FailClosed(Base):
    def cookie(self, app):
        secret, _ = app.devices.add("the desk", 90)
        return "%s=%s" % (collector.COOKIE_NAME, secret)

    def off(self, why_part, app=None):
        app = app or self.make()
        http = self.serve(app)
        self.assertEqual(self.get(http=http)[0], 401, why_part)
        cookie = self.cookie(app)
        st, _, body = http.request("GET", "/api/devices", auth=False, headers={"Cookie": cookie})
        self.assertEqual(st, 200, "the devices work as before")
        door = json.loads(body)["front_door"]
        self.assertFalse(door["on"])
        self.assertIn(why_part, door["why"])
        self.assertNotIn(SECRET, body.decode())
        return door

    def test_no_file(self):
        os.remove(self.key)
        self.off("no secret file")

    def test_a_file_anyone_else_can_read(self):
        self.write(SECRET, mode=0o640)
        self.off("readable by others")
        self.write(SECRET, mode=0o604)
        self.off("readable by others")

    def test_an_empty_or_short_secret(self):
        self.write("")
        self.off("empty")
        self.write("short")
        self.off("too short")

    def test_an_empty_list(self):
        self.off("no users", app=self.make(users=()))

    def test_a_link_is_not_followed(self):
        real = self.key + ".real"
        os.rename(self.key, real)
        os.symlink(real, self.key)
        self.off("not a plain file")

    def test_headers_sent_while_it_is_off_are_ignored_not_counted(self):
        app = self.make(users=())
        http = self.serve(app)
        for _ in range(25):
            self.assertEqual(self.get(http=http)[0], 401)
        st, _, _ = http.request("POST", "/api/login", auth=False, body=json.dumps({"token": TOKEN}).encode())
        self.assertEqual(st, 204, "a front door that is off counts nothing: the token logs in as before")


class Shown(Base):
    def test_health_s_devices_say_this_browser_is_in_by_the_front_door_with_the_user(self):
        st, _, body = self.get("/api/devices")
        self.assertEqual(st, 200)
        doc = json.loads(body)
        self.assertEqual(doc["signed_in"], {"by": "front door", "user": "owner@example.invalid"})
        self.assertEqual(doc["front_door"], {"on": True, "why": None})
        self.assertNotIn(SECRET, body.decode())
        self.assertNotIn(SECRET_H, body.decode())
        self.assertNotIn(USER_H, body.decode())
        self.assertFalse(any(d.get("this") for d in doc["devices"]))

    def test_and_as_a_remembered_device_by_its_name(self):
        st, h, _ = self.http.request("POST", "/api/login", auth=False,
                                     body=json.dumps({"token": TOKEN, "name": "the desk"}).encode())
        cookie = h["set-cookie"].split(";", 1)[0]
        doc = json.loads(self.http.request("GET", "/api/devices", auth=False, headers={"Cookie": cookie})[2])
        self.assertEqual(doc["signed_in"], {"by": "device", "name": "the desk"})

    def test_an_action_by_the_front_door_is_logged_without_the_user_or_secret(self):
        log = os.path.join(self.t.root, "actions.jsonl")
        app = self.make(actions_log=log)
        app.presence = None
        http = self.serve(app)
        handler = collector.Handler.__new__(collector.Handler)
        handler.server = http.srv
        handler._device, handler._door = None, "owner@example.invalid"
        handler._log_action("here 30")
        with open(log) as h:
            entry = json.loads(h.read())
        self.assertEqual(entry["device"], None)
        self.assertEqual(entry["by"], "front door")
        self.assertNotIn("owner@example.invalid", json.dumps(entry))


class Unset(unittest.TestCase):
    def test_with_no_front_door_the_monitor_behaves_as_before(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        http = Http(t.app(), login=False)
        self.addCleanup(http.close)
        st, _, _ = http.request("GET", "/api/snapshot", auth=False, headers={SECRET_H: SECRET, USER_H: "owner"})
        self.assertEqual(st, 401)
        self.assertIsNotNone(http.login(TOKEN))

    def test_the_settings(self):
        import factory_config
        t = Tree()
        self.addCleanup(t.close)
        path = t.factory_toml()
        config = factory_config.load(path)
        mon = config.monitor
        self.assertEqual((mon["front_door_users"], mon["front_door_user_header"], mon["front_door_secret_header"]),
                         ([], "X-Forwarded-User", "X-Factory-Front-Door"))
        self.assertEqual(mon["front_door_secret_file"],
                         os.path.join(config.layout["tools_dir"], "monitor", "front-door.key"))
        door = collector.front_door_of(config)
        self.assertEqual(door.state()[1], "off: no users are listed (monitor.front_door_users)")
        for bad in ('front_door_users = "owner"', "front_door_users = [1]", 'front_door_users = [""]',
                    'front_door_user_header = "X User"', 'front_door_secret_header = ""',
                    'front_door_secret_header = "X-Forwarded-User"',
                    'front_door_secret_file = "%s/elsewhere/front-door.key"' % t.root,        # the first review:
                    'front_door_secret_file = "vault/front-door.key"'):                     # outside tools_dir
            with open(path, "w") as h:
                h.write(__import__("_samples").toy_factory_toml(t.root, meter=t.meter, extra="\n[monitor]\n%s\n" % bad))
            with self.assertRaises(factory_config.ConfigError, msg=bad):
                factory_config.load(path)


if __name__ == "__main__":
    unittest.main()
