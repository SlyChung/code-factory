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
                                      ("Jane Doe", None, "jane_doe"), ("x", "ci-runner", "ci-runner")):
            owner = {"name": name}
            if mailbox:
                owner["mailbox"] = mailbox
            data = {"project": {"name": "toy", "root": "."}, "owner": owner, "layout": {"vault": "vault"}}
            c = factory_config.Config(data, os.path.join(tempfile.gettempdir(), "factory.toml"))
            self.assertEqual(c.owner_mailbox, expect, name)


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
