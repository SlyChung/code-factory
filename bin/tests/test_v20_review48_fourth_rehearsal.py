#!/usr/bin/env python3
"""V20: the fourth review of #48 (package 12), the rehearsal half, each red first.

  LoginShell   1 (blocking): Claude Code builds an agent's tool shell as a LOGIN shell with the rc file sourced, so
               ~/.profile, ~/.bash_profile (Ubuntu's stock ~/.profile puts ~/.local/bin first) are read too, with or
               without a ~/.bashrc. own_factory asks a login shell, and names the login files in its refusal.
               3: a line behind ~/.bashrc's "interactive only" guard is never reached by that shell: not refused.
  KitRow       the package's ask: the rehearsal's first row reads which kit each agent's `factory` commands ran
               (kitseen.py), seen only when every agent ran this clone; a kit before v20 records nothing.
  StartRefused 2: a start factory-up refused is a red finding on Health with factory-up's words, until a start of
               that agent goes through.

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    cd bin/tests && python3 -m unittest test_v20_review48_fourth_rehearsal
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import watched as Wd  # noqa: E402
from test_v20_review48_third import BIN, KIT, PREPEND, GUARDED, another_factory, rc  # noqa: E402

SKEL = "/etc/skel"
NOW = Wd.NOW


def write(home, name, text):
    with open(os.path.join(home, name), "w") as h:
        h.write(text)


def skel(name):
    with open(os.path.join(SKEL, name)) as h:
        return h.read()


class LoginShell(unittest.TestCase):

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-login-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.local, self.other = another_factory(self.home, self.tmp)
        self.env = {"HOME": self.home, "SHELL": "/bin/bash", "PATH": "/usr/bin:/bin", "TERM": "dumb"}

    def problem(self):
        import own_factory
        return own_factory.problem(BIN, self.env)

    def test_a_line_in_profile_with_no_bashrc_is_named(self):
        write(self.home, ".profile", PREPEND)
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertIn(self.other, why)
        self.assertIn(os.path.join(self.home, ".profile"), why)

    def test_a_line_in_bash_profile_is_named(self):
        write(self.home, ".bash_profile", PREPEND)
        rc(self.home, "")
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertIn(os.path.join(self.home, ".bash_profile"), why)

    @unittest.skipUnless(os.path.isfile(os.path.join(SKEL, ".profile")), "no /etc/skel/.profile on this machine")
    def test_a_stock_profile_and_bashrc_with_local_bin_there_is_refused(self):
        write(self.home, ".profile", skel(".profile"))
        if os.path.isfile(os.path.join(SKEL, ".bashrc")):
            write(self.home, ".bashrc", skel(".bashrc"))
        self.assertIn(self.other, self.problem() or "")

    def test_a_guarded_line_in_profile_keeps_this_kit_first(self):
        write(self.home, ".profile", GUARDED)
        self.env["PATH"] = self.local + os.pathsep + self.env["PATH"]     # the folder is on the PATH: the guard holds
        self.assertIsNone(self.problem())

    def test_no_login_file_and_no_rc_finds_this_kit(self):
        self.assertIsNone(self.problem())

    def test_a_line_behind_the_interactive_guard_is_not_refused(self):
        rc(self.home, 'case $- in *i*) ;; *) return;; esac\n' + PREPEND)    # the shape of Ubuntu's own ~/.bashrc
        self.assertIsNone(self.problem())

    def test_the_refusal_gives_the_owner_s_own_check(self):
        write(self.home, ".profile", PREPEND)
        self.assertIn("-l -c", self.problem() or "")


class KitRow(Wd.Watched):

    def setUp(self):
        super().setUp()
        import kitseen
        try:            # the fixture's own `factory` commands, run in an agent's folder, note this kit already
            os.remove(kitseen.path(self.config()))
        except FileNotFoundError:
            pass

    def row(self):
        import rehearsal
        return rehearsal.row_kit(self.config(), None, [], None)

    def test_it_is_the_checklist_s_first_row(self):
        import rehearsal
        self.assertEqual(rehearsal.ROWS[0][0], "kit")

    def test_no_agent_noted_is_not_seen(self):
        self.assertTrue(self.row().startswith("not seen"), self.row())

    def test_every_agent_on_this_kit_is_seen(self):
        import kitseen
        config = self.config()
        for stem in config.agents:       # the fifth review: what each agent's shell finds is noted too
            self.assertTrue(kitseen.note(config, stem, NOW, finds=os.path.join(BIN, "factory")))
        self.assertTrue(self.row().startswith("seen "), self.row())

    def test_an_agent_on_another_kit_is_named(self):
        import kitseen
        config = self.config()
        other = os.path.join(self.root, "bin", "factory")
        for stem in config.agents:       # the fifth review: the row names what the agent's shell finds
            kitseen.note(config, stem, NOW, finds=os.path.join(BIN, "factory") if stem != "builders" else other)
        row = self.row()
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn("builders's shell finds %s" % os.path.realpath(other), row)

    def test_an_agent_is_noted_once(self):
        import kitseen
        config = self.config()
        mine = os.path.join(BIN, "factory")
        self.assertTrue(kitseen.note(config, "builders", NOW, finds=mine))
        self.assertFalse(kitseen.note(config, "builders", NOW + 60, finds=mine))
        self.assertEqual(kitseen.read(config)["builders"]["t"], NOW)


class StartRefused(Wd.Watched):

    def test_a_refused_start_is_a_red_finding_until_a_start_goes_through(self):
        import floor
        config = self.config()
        floor.start_result(config, "builders", 1, "", "factory-up: builders: not started: an agent's Bash tool would "
                                                      "run /x/factory\n")
        found = [f for f in floor.findings(config) if floor.finding_kind(f) == "start refused"]
        self.assertEqual(len(found), 1, floor.findings(config))
        self.assertIn("not started", found[0]["what"])
        self.assertIn("start refused", floor.RED_FINDINGS)
        self.assertTrue(floor.cause_stands(config, found[0], NOW))
        floor.start_result(config, "builders", 0, "", "")
        self.assertFalse(floor.cause_stands(config, found[0], NOW))


if __name__ == "__main__":
    unittest.main()
