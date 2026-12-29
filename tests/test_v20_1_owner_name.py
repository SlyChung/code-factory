#!/usr/bin/env python3
"""v20.1 (K3): a user name with a hyphen.

`factory init --yes` takes the owner's name from git, else from the operating system's user name, and made the owner's
mailbox from it with hyphens and dots kept; every owner's letter is signed with that mailbox, and a letter's sender must
be a stem (lowercase letters, digits and _). So on a server whose user name has a hyphen, `factory new` and every other
owner's command that files a letter failed with `ValueError: '<name>' is not a stem` (7 kit tests there). What holds now:

  - the sender on an owner's letter is the factory's configured owner mailbox; init's default for it is the owner's
    name made into a stem by one function (`mailnames.stem`), the same everywhere;
  - a mailbox that is not a stem gives one line naming the setting to set, never a traceback;
  - the owner check (who may run an owner's command: the operating system's user) is not changed.

    python3 -m unittest discover -s tests -p 'test_v20_1_owner_name.py'
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "bin"
sys.path[:0] = [str(BIN), str(REPO / "hooks")]
import mailnames  # noqa: E402

NAMES = {"ci-runner": "ci_runner", "first.last": "first_last", "Owner": "owner"}


class OneFunction(unittest.TestCase):
    def test_a_name_is_made_into_a_stem(self):
        for name, stem in dict(NAMES, bob="bob", **{"Jane Doe": "jane_doe", "-x-": "x"}).items():
            self.assertEqual(mailnames.stem(name), stem, name)
            self.assertTrue(mailnames.SENDER_RE.fullmatch(stem))

    def test_a_name_with_nothing_to_keep_is_none(self):
        for name in ("", "---", "李雷", None):
            self.assertIsNone(mailnames.stem(name), name)


class AFreshFactory(unittest.TestCase):
    """The seven failing tests' shape: init --yes, then an owner's command that files a letter, as a user whose name is
    not a stem, read through the environment the kit reads (USER, LOGNAME), with no git name to take first."""

    def factory(self, user):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-1-owner-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC", USER=user, LOGNAME=user, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.path.join(tmp, "no-gitconfig"))

        def run(*args, ok=True):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=root, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            if ok:
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r
        toml = os.path.join(root, "factory", "factory.toml")
        return root, toml, env, run

    def test_init_then_new_trade_works_whatever_the_user_name(self):
        for user, stem in NAMES.items():
            with self.subTest(user=user):
                root, toml, env, run = self.factory(user)
                run("init", "--yes")
                with open(toml, encoding="utf-8") as h:
                    text = h.read()
                self.assertIn('mailbox = "%s"' % stem, text)
                env["FACTORY_TOML"] = toml
                run("new", "trade", "shop", "--dir", "shop", "--apply")
                letters = [os.path.basename(p) for p in glob.glob(os.path.join(root, "mail", "**", "*.md"),
                                                                  recursive=True)]
                signed = [n for n in letters if (mailnames.parse(n) or {}).get("sender") == stem]
                self.assertTrue(signed, letters)

    def set_owner(self, toml, name, mailbox):
        with open(toml, encoding="utf-8") as h:
            lines = h.read().split("\n")
        at = lines.index("[owner]")
        lines[at + 1:at + 3] = ['name = "%s"' % name] + (['mailbox = "%s"' % mailbox] if mailbox else [])
        with open(toml, "w", encoding="utf-8") as h:
            h.write("\n".join(lines))

    def test_the_install_stops_before_it_writes_when_the_old_folder_holds_the_letters(self):
        """Review 2 of v20.1 (finding 2): the install hands over to v20.1's own installer, which reads the settings with
        v20.1's code: an owner's name that is not a stem, its letters in the old folder and no [owner] mailbox stops it
        with the rename to make, before the plan and before anything is written."""
        root, toml, env, run = self.factory("robin")
        run("init", "--yes")
        self.set_owner(toml, "Jane Doe", None)
        old = os.path.join(root, "mail", "jane doe")
        os.makedirs(old)
        with open(os.path.join(old, "2026-12-01_job-7_from-shop.md"), "w", encoding="utf-8") as h:
            h.write("a letter\n")
        with open(toml, encoding="utf-8") as h:
            before = h.read()
        env.update(FACTORY_TOML=toml, FACTORY_KIT_HANDOVER="v20.1", FACTORY_KIT_CHECKOUT=str(REPO))
        r = run("apply", "kit", "v20.1", ok=False)
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        for words in ("rename the folder jane doe to jane_doe", "or set [owner] mailbox", "nothing was done"):
            self.assertIn(words, out)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("window", out)
        self.assertEqual(os.listdir(old), ["2026-12-01_job-7_from-shop.md"])
        self.assertFalse(os.path.exists(os.path.join(root, "mail", "jane_doe")))
        with open(toml, encoding="utf-8") as h:
            self.assertEqual(h.read(), before)

    def assert_one_clear_line(self, r):
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("[owner] mailbox", out)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("ValueError", out)

    def test_a_mailbox_that_is_not_a_stem_names_the_setting(self):
        root, toml, env, run = self.factory("owner")
        run("init", "--yes")
        self.set_owner(toml, "ci-runner", "ci-runner")         # as v20's init wrote it on such a server
        env["FACTORY_TOML"] = toml
        r = run("new", "trade", "shop", "--dir", "shop", "--apply", ok=False)
        self.assert_one_clear_line(r)
        self.assertIn("ci_runner", r.stdout + r.stderr)        # the stem it could be

    def test_an_owner_name_with_nothing_to_keep_names_the_setting(self):
        root, toml, env, run = self.factory("owner")
        run("init", "--yes")
        self.set_owner(toml, "李雷", None)
        env["FACTORY_TOML"] = toml
        self.assert_one_clear_line(run("new", "trade", "shop", "--dir", "shop", "--apply", ok=False))

    def test_a_working_mailbox_is_kept_as_it_is(self):
        import factory_config
        for name, mailbox, expect in (("robin", None, "robin"), ("Robin", None, "robin"), ("bob_", None, "bob_"),
                                      ("Jane Doe", None, "jane_doe"), ("x", "ci_runner", "ci_runner"), ("x", "ci-runner", None)):
            owner = {"name": name}
            if mailbox:
                owner["mailbox"] = mailbox
            data = {"project": {"name": "toy", "root": "."}, "owner": owner, "layout": {"vault": "vault"}}
            path = os.path.join(tempfile.gettempdir(), "factory.toml")
            if expect is None:                        # v2.0.0 (K2): it is a task's last part and a letter's sender
                with self.assertRaisesRegex(factory_config.ConfigError, r"\[owner\] mailbox .* like ci_runner"):
                    factory_config.Config(data, path)
                continue
            self.assertEqual(factory_config.Config(data, path).owner_mailbox, expect, name)


class TheOwnersBox(unittest.TestCase):
    """Review 1 of v20.1 (finding 7): the owner's mailbox is checked at config load against the boxes that exist. It may
    not be an agent's mailbox, the issues box, the broadcast box or the runs box; and with it unset, where letters went
    to the owner's name lowercased (a folder the cleaning now moves), the folder found there and not at the cleaned name
    stops the load with the rename to make. Each is one line, a ConfigError."""

    def config(self, owner, folders=(), agents=None):
        import factory_config
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-1-box-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for f in folders:
            os.makedirs(os.path.join(tmp, "mail", f))
        data = {"project": {"name": "toy", "root": "."}, "owner": owner, "layout": {"vault": "vault"}}
        if agents:
            data["agents"] = agents
        return lambda: factory_config.Config(data, os.path.join(tmp, "factory.toml"))

    def assert_stops(self, make, *words):
        import factory_config
        with self.assertRaises(factory_config.ConfigError) as caught:
            make()
        said = str(caught.exception)
        self.assertNotIn("\n", said)
        self.assertIn("[owner] mailbox", said)
        for w in words:
            self.assertIn(w, said)

    def test_a_cleaned_name_that_is_a_box_already_stops(self):
        for name, box in (("Issues.", "issues"), ("Vault?", "vault"), ("Runs.", "runs"), ("Everybody!", "everybody"),
                          ("Planner", "planner")):
            with self.subTest(name=name):
                self.assert_stops(self.config({"name": name}), repr(box))

    def test_a_mailbox_set_to_a_box_stops(self):
        for box in ("issues", "vault", "runs", "everybody", "builders"):
            with self.subTest(box=box):
                self.assert_stops(self.config({"name": "x", "mailbox": box},
                                              agents={"builders": {"type": "trade"}}), repr(box))

    def test_the_old_lowercased_folder_without_the_cleaned_one_stops_with_the_rename(self):
        self.assert_stops(self.config({"name": "Jane Doe"}, folders=["jane doe"]), "jane doe", "jane_doe", "rename")

    def test_no_stop_when_the_cleaned_folder_is_there_or_neither_is(self):
        self.assertEqual(self.config({"name": "Jane Doe"}, folders=["jane doe", "jane_doe"])().owner_mailbox, "jane_doe")
        self.assertEqual(self.config({"name": "Jane Doe"})().owner_mailbox, "jane_doe")
        self.assertEqual(self.config({"name": "Jane Doe", "mailbox": "jd"}, folders=["jane doe"])().owner_mailbox, "jd")

    def test_a_valid_name_changes_nothing(self):
        self.assertEqual(self.config({"name": "robin"}, folders=["robin"])().owner_mailbox, "robin")
        self.assertEqual(self.config({"name": "Robin"}, folders=["robin"])().owner_mailbox, "robin")

class TheOwnerCheck(unittest.TestCase):
    """Who may run an owner's command is the operating system's user, unchanged: a request as the user's own name runs
    unasked; one as its stem is another user's."""

    def test_the_owner_is_the_user_name_as_it_is(self):
        import standing
        req = {"fields": {"user": "ci-runner"}, "block": "true\n"}
        old = {k: os.environ.get(k) for k in ("USER", "LOGNAME")}
        os.environ.update(USER="ci-runner", LOGNAME="ci-runner")
        try:
            self.assertIsNone(standing.never(req))
            self.assertIn("not as the owner's own user", standing.never(dict(req, fields={"user": "ci_runner"})))
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
