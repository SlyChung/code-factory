#!/usr/bin/env python3
"""v2.0.0 (part 3, K3): what the owner sets up for the pushes: the helper, its key and its sudoers line, and what Health says of them.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_push_key.py'
"""
import contextlib
import datetime
import io
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_pushing as P  # noqa: E402

HOUR, KEY, NOW = P.HOUR, P.KEY, P.NOW


class TheKey(P.Pushing):
    WEB = "https://example.invalid/toys/store.git"

    def test_no_remote_is_said_once(self):
        self.assertEqual(self.health(), [])
        self.merged({"notes.txt": "two\n"})
        self.assertEqual([k for k, _ in self.health()], ["push once"])
        self.assertEqual(self.health(NOW + 25 * HOUR), [])
        self.assertEqual(self.pushing.work(self.config(), NOW), [])

    def test_no_key(self):
        self.to(self.WEB)
        self.setup()
        self.assertEqual(self.health(), [("push", "nothing is pushed to example.invalid: there is no key for it. The owner runs `factory push key`")])
        self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=lambda *a: self.fail("with no key")), [])

    def key(self, *more, key=KEY):
        out = io.StringIO()
        import fleetlib
        with mock.patch.dict(os.environ, FACTORY_TOML=self.toml), mock.patch.object(fleetlib, "_CONFIG", None), mock.patch.object(self.pushing.getpass, "getpass", return_value=key), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch.object(self.pushing.time, "time", return_value=NOW):
            try:
                self.pushing.body(["key", *more], None)
            except Exception as problem:  # noqa: BLE001
                out.write(str(problem))
        self.assertNotIn(KEY, out.getvalue())
        return out.getvalue()

    def day(self, n):
        return (datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc).date() + datetime.timedelta(days=n)).isoformat()

    def test_one_command_puts_the_key_in_where_only_root_reads_it(self):
        self.to(self.WEB)
        said = self.key("--expires", self.day(90))
        at = os.path.join(self.lib, "push", "toyworks")
        self.assertIn("installed: the key", said)
        self.assertEqual(os.stat(os.path.join(at, "key.json")).st_mode & 0o777, 0o600)
        with open(os.path.join(at, "key.json")) as h:
            self.assertEqual(json.load(h)["key"], KEY)
        with open(os.path.join(at, "settings.json")) as h:
            text = h.read()
        self.assertNotIn(KEY, text)
        self.assertEqual(json.loads(text)["key"]["expires"], self.day(90))
        with open(os.path.join(self.sudoers, "code-factory-fleet-push-toyworks")) as h:
            self.assertRegex(h.read(), r"^\w+ ALL=\(root\) NOPASSWD: \S+/fleet-push-toyworks \[a-z\]\*\n$")
        self.assertEqual({a[-2] for a in self.asked() if a[0] == "install" and "-d" not in a}, {"/dev/stdin"}, "no file on the way that he, and so an agent, can write")
        self.assertEqual(self.health(), [])
        self.assertEqual(self.setup(), [], "again: nothing to change, and the key stays")
        self.to("https://other.invalid/toys/store.git")
        self.setup()
        self.assertEqual(self.health()[0][1], "nothing is pushed to other.invalid: there is no key for it. The owner runs `factory push key`")
        self.parts(self.WEB)
        with self.assertRaisesRegex(Exception, "are on example.invalid and other.invalid: there is one key"):
            self.setup()
        for root, _, names in os.walk(self.root):
            for name in names:
                if (root, name) != (at, "key.json"):
                    with open(os.path.join(root, name), "rb") as h:
                        self.assertNotIn(KEY.encode(), h.read(), os.path.join(root, name))

    def test_a_setup_after_the_helper_is_gone_keeps_the_key(self):
        self.to(self.WEB)
        self.key("--expires", self.day(90))
        os.remove(self.config().ops["push_bin"])
        self.assertTrue(any("helper" in d for d in self.setup()))
        self.assertEqual(self.health(), [])

    def test_with_no_key_a_folder_is_pushed_and_the_rest_is_no_failure(self):
        self.to()
        self.parts(self.WEB)
        self.setup()
        self.assertEqual([n for n, _ in self.pushing.work(self.config(), NOW)], ["store"])
        self.assertEqual([k for k, _ in self.health(NOW + 48 * HOUR)], ["push"])

    def test_a_new_key_is_tried_at_once(self):
        self.to(self.WEB)
        self.key("--expires", "never")
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "the key expired")):
            for n in range(5):
                self.pushing.work(self.config(), NOW + n * HOUR)
            self.assertEqual(self.pushing.work(self.config(), NOW + 4 * HOUR + 60), [])
            at = os.path.join(self.lib, "push", "toyworks", "key.json")
            os.utime(at, (NOW + 4 * HOUR + 30,) * 2)
            self.assertEqual(len(self.pushing.work(self.config(), NOW + 4 * HOUR + 60)), 1)

    def test_a_helper_that_is_another_factory_s(self):
        self.to()
        config = self.config()
        import fleetkit
        at = fleetkit.registry_path(config)
        os.makedirs(os.path.dirname(at), 0o755, exist_ok=True)
        entry = dict(fleetkit.registry_entry(config, "v2.0.0", True), root="/srv/other", seal_bin="/usr/local/sbin/fleet-seal-other")
        with open(at, "w") as h:
            json.dump({"factories": {"other": entry}}, h)
        with self.assertRaisesRegex(Exception, "push helper is .* too: set ops.push_bin"):
            self.setup()
        self.space("store", "builders", **self.more)
        open(config.ops["push_bin"], "w").close()
        with self.assertRaisesRegex(Exception, "push helper is .* too: set ops.push_bin"):
            self.setup()
        self.assertTrue(os.path.exists(config.ops["push_bin"]), "the other's is not taken away")
        os.remove(config.ops["push_bin"])
        self.to()
        with open(at, "w") as h:
            json.dump({"factories": {"other": dict(entry, push_bin="/x/fleet-push-other")}}, h)
        self.assertTrue(self.setup())
        with mock.patch.object(self.pushing, "folder_name", return_value="the-same"), self.assertRaisesRegex(Exception, "key for pushing would be this factory's too"):
            self.setup()

    def test_a_rehearsal_removed_leaves_nothing_of_it(self):
        self.to(self.WEB)
        self.key("--expires", "never")
        import rehearsal
        got = rehearsal.machine(self.config(), {"slug": "toyworks", "dispatch_dir": self.lib})
        self.assertEqual({a[1] for _, a in got if a[0] == "rm"} >= {self.config().ops["push_bin"], os.path.join(self.lib, "push", "toyworks"),
                                                                  os.path.join(self.sudoers, "code-factory-fleet-push-toyworks")}, True, got)

    def test_a_project_s_name_that_is_no_file_s(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(__import__("re").sub(r'(?m)^name = .*$', 'name = "Toy.works"', text, count=1).replace("push_bin", "#push_bin", 1))
        config = self.config()
        self.assertEqual(os.path.basename(self.pushing.sudoers_file(config)), "code-factory-fleet-push-toy-works", "each factory's own, whatever its helper's name")
        with mock.patch.dict(config.ops, push_bin="/opt/b/fleet-push-main"):
            self.assertTrue(self.pushing.sudoers_file(config).endswith("push-toy-works"))
        self.assertEqual((config.ops["push_bin"], os.path.basename(self.pushing.push_dir(config))), ("/usr/local/sbin/fleet-push-toy-works", "toy-works"))
        with open(self.toml, "w") as h:
            h.write(text.replace("fleet-push-toyworks", "fleet-push", 1))
        with self.assertRaisesRegex(Exception, "starts with fleet-push-"):
            self.config()

    def test_its_last_week_and_its_end(self):
        self.to(self.WEB)
        self.key("--expires", self.day(30))
        self.assertEqual(self.health(NOW + 22 * 24 * HOUR), [])
        self.assertEqual(self.health(NOW + 23 * 24 * HOUR), [("push", "the key the pushes use ends on %s, in 7 days: `factory push key` with a new one" % self.day(30))])
        self.assertEqual(self.health(NOW + 30 * 24 * HOUR)[0][0], "push red")

    def test_what_is_no_key_or_no_day(self):
        self.to(self.WEB)
        self.assertIn("is over", self.key("--expires", self.day(0)))
        self.assertIn("YYYY-MM-DD", self.key("--expires", "soon"))
        self.assertIn("that is no key", self.key("--expires", "never", key="two words"))
        self.assertFalse(os.path.exists(os.path.join(self.lib, "push")))

    def test_a_sudoers_line_sudo_does_not_take_is_taken_out(self):
        self.to(self.WEB)
        open(os.path.join(self.sudoers, "refuse"), "w").close()
        self.assertIn("sudo does not take the line", self.key("--expires", "never"))
        self.assertEqual(os.listdir(self.sudoers), ["refuse"])
        self.assertNotIn("rm", [a[0] for a in self.asked()])
        self.assertFalse([a for a in self.asked() if a[0] == "install" and a[-1].startswith(self.sudoers)], "never where sudo reads it")

    def test_a_place_that_is_not_root_s_alone(self):
        self.to()
        with mock.patch.object(self.pushing, "ROOT", (0, 0), create=True), self.assertRaisesRegex(Exception, "ops.push_bin is .* is not root's alone"):
            self.setup()
        theirs = os.path.join(self.root, "theirs")
        os.makedirs(theirs)
        os.chmod(theirs, 0o777)
        os.symlink(os.path.join(self.root, "sbin"), os.path.join(theirs, "sbin"))
        self.assertEqual(self.pushing._others_could_change(os.path.join(theirs, "sbin", "fleet-push-toyworks")), theirs, "a link they could turn")
        os.symlink(theirs, os.path.join(self.root, "sbin", "far"))
        self.assertEqual(self.pushing._others_could_change(os.path.join(self.root, "sbin", "far", "fleet-push-toyworks")), os.path.join(self.root, "sbin", "far"))
        os.makedirs(self.lib)
        os.chmod(self.lib, 0o777)
        with self.assertRaisesRegex(Exception, "ops.dispatch_dir is .* is not root's alone"):
            self.setup()
        self.assertEqual(os.listdir(self.lib) + os.listdir(self.sudoers), [])

    def test_going_back_to_a_release_with_no_pushes_names_what_stays(self):
        import subprocess
        import wayback
        self.to(self.WEB)
        point = {"kit": self.root, "push": self.pushing.places(self.config())}
        for has, there, lines in ((1, False, 0), (1, True, 1), (0, True, 0)):
            if there:
                self.key("--expires", "never")
            with mock.patch.object(wayback, "_git", lambda *a: subprocess.CompletedProcess(a, has if a[1] == "cat-file" else 0, "", "")):
                got = wayback.left_open(point, "abc")
            self.assertEqual(len(got), lines, got)
            for path in point["push"] if lines else ():
                self.assertIn(path, got[0])

    def test_a_user_s_name_with_a_dot(self):
        self.to()
        with mock.patch.object(self.pushing.getpass, "getuser", return_value="Toy.maker"):
            self.setup()
        with open(os.path.join(self.sudoers, "code-factory-fleet-push-toyworks")) as h:
            self.assertRegex(h.read(), r"^Toy\.maker ALL=")
        with mock.patch.object(self.pushing.getpass, "getuser", return_value="toy maker"), self.assertRaisesRegex(Exception, "cannot be written in a sudoers line"):
            self.setup()

    def test_with_no_remote_left_what_is_root_s_goes(self):
        self.to(self.WEB)
        self.key("--expires", "never")
        self.space("store", "builders", **self.more)
        with mock.patch.object(os.path, "lexists", side_effect=lambda p, was=os.path.lexists: not p.startswith(self.sudoers) and was(p)):
            self.assertIn("taken away", self.setup()[0], "sudo's folder may be closed to him")
        self.assertEqual((os.listdir(self.sudoers), os.path.exists(self.config().ops["push_bin"]), os.listdir(os.path.join(self.lib, "push"))), ([], False, []))
        with self.assertRaisesRegex(Exception, "no space has a remote"):
            self.setup()

    def test_a_key_no_remote_uses_any_more(self):
        self.to(self.WEB)
        self.key("--expires", self.day(30))
        self.to()
        self.assertEqual([w for _, w in self.health(NOW + 31 * 24 * HOUR) if "the key" in w], [], "whose end nobody needs to know")
        self.assertIn("nothing for the key: no space's remote is on example.invalid any more, so it is taken away", self.setup())
        self.assertFalse(os.path.exists(os.path.join(self.lib, "push", "toyworks", "key.json")))
        self.assertIsNone(self.pushing.put_there(self.config())["key"])
        self.assertIn("no space's remote takes a key", self.key("--expires", "never"))

    def test_a_key_typed_with_the_command_is_not_kept(self):
        self.to(self.WEB)
        import factorycli
        import fleetlib
        with mock.patch.dict(os.environ, FACTORY_TOML=self.toml), mock.patch.object(fleetlib, "_CONFIG", None), contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(said):
            os.environ.pop("CLAUDECODE", None)
            for argv in (["key", KEY], ["key", "--expires", KEY], [KEY]):
                self.assertNotEqual(factorycli.main(["push"] + argv), 0)
        log = self.config().at_root(self.config().ops["run_log"])
        with open(log) as h:
            text = h.read()
        self.assertIn("push", text)
        self.assertNotIn(KEY, text + said.getvalue())

    def test_a_space_whose_orders_have_no_copies(self):
        self.to(own_copies=False)
        self.assertRegex(self.health()[0][1], "^store is not pushed: its orders work in its own folder")
        self.assertEqual(len(self.health()), 1)
        self.assertEqual(self.pushing.work(self.config(), NOW), [])
        with self.assertRaisesRegex(Exception, "own_copies is off"):
            self.setup()
        self.to(self.WEB)
        self.key("--expires", "never")
        self.to(self.WEB, own_copies=False)
        with self.assertRaisesRegex(Exception, "what is installed stays as it is"):
            self.setup()
        self.assertTrue(os.path.exists(os.path.join(self.lib, "push", "toyworks", "key.json")), "no key is shown twice")

    def test_remotes_changed_since_are_named(self):
        self.to()
        self.setup()
        self.to(self.WEB)
        self.assertIn("the push helper does not go by what factory.toml says of it yet", self.health()[0][1])
        self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=lambda *a: self.fail("not set up")), [])


if __name__ == "__main__":
    unittest.main()
