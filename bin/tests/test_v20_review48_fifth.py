#!/usr/bin/env python3
"""V20: the fifth review of #48 (package 14), with the rulings of 2026-12-08 (evening), each red first.

  KitRowShell      ruling 1 (blocking 1): the kit row proves the agent's own shell, not one run of the clone. Each
                   `factory` command notes what a bare `factory` resolves to on its own PATH; the row is seen only when
                   every agent has a note and every note finds this clone's bin/factory. A note that finds another is
                   kept, never overwritten: "seen to fail: <agent>'s shell finds <path>".
  ClockOnTransition ruling 2 (blocking 2): in a hold, the told clock is cleared only on the pass where nothing was
                   withheld for that agent before and something is now; a change to an already-withheld list clears
                   nothing, and the "not told" line is still written on every change.
  RehearsalGate    ruling 3: the rehearsal writes a short lead (and a short resume) into its own factory.toml; the
                   ceiling stays the default's, since one under the account's use would hold it all week.
  ShutNotCounted   ruling 4: the shut letter is recorded as its own kind and does not count toward reports_per_day.
  OwnerNameAndFrom ruling 5: the owner's mark needs the name's sender and the From: line both to be the owner.
  Words            ruling 7: the shut letter gives the week's reset with its day; the refusal names the file that holds
                   the PATH line where it can tell, and does not mention ~/.bashrc when there is none.
  (ruling 8, `factory check vault --provisional` for the vault, is in hooks/read_fence/tests/
  test_vault_board_commands.py, VaultProvisional.)

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    cd bin/tests && python3 -m unittest test_v20_review48_fifth
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import watched as Wd  # noqa: E402
import test_v19_6_pace as T  # noqa: E402
from test_v20_review48_third import BIN, KIT, another_factory, rc  # noqa: E402
from test_v20_review48_fourth_gate import write_letter  # noqa: E402
from test_v20_review49_second import meter  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
MINE = os.path.realpath(os.path.join(BIN, "factory"))


class KitRowShell(Wd.Watched):

    def setUp(self):
        super().setUp()
        import kitseen
        try:            # the fixture's own `factory` commands, run in an agent's folder, note this kit already
            os.remove(kitseen.path(self.config()))
        except FileNotFoundError:
            pass
        self.old = os.path.join(self.root, "old-kit", "bin", "factory")
        os.makedirs(os.path.dirname(self.old))
        with open(self.old, "w") as h:
            h.write("#!/bin/sh\nexit 2\n")
        os.chmod(self.old, 0o755)

    def row(self):
        import rehearsal
        return rehearsal.row_kit(self.config(), None, [], None)

    def test_every_agent_s_shell_finding_this_clone_is_seen(self):
        import kitseen
        config = self.config()
        for stem in config.agents:
            kitseen.note(config, stem, NOW, finds=MINE)
        self.assertTrue(self.row().startswith("seen "), self.row())

    def test_a_shell_on_the_old_checkout_that_then_runs_the_clone_by_path_is_seen_to_fail(self):
        """The review's OldThenByPath: the bare `factory` is v18 (it notes nothing); the agent then runs
        <clone>/bin/factory by path once, from a shell whose bare `factory` is still v18."""
        import kitseen
        config = self.config()
        for stem in config.agents:
            kitseen.note(config, stem, NOW, finds=self.old if stem == "builders" else MINE)
        row = self.row()
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn("builders's shell finds %s" % os.path.realpath(self.old), row)

    def test_a_later_session_on_the_old_checkout_is_kept_never_overwritten(self):
        """The review's OnceOnly: the first session's shell found the clone, a later one's finds v18; and a third,
        on the clone again, does not hide it."""
        import kitseen
        config = self.config()
        for stem in config.agents:
            kitseen.note(config, stem, NOW, finds=MINE)
        kitseen.note(config, "builders", NOW + 60, finds=self.old)
        kitseen.note(config, "builders", NOW + 120, finds=MINE)
        row = self.row()
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn(os.path.realpath(self.old), row)
        self.assertEqual(kitseen.read(config)["builders"]["finds"], os.path.realpath(self.old))

    def test_a_shell_that_finds_no_factory_is_seen_to_fail(self):
        import kitseen
        config = self.config()
        for stem in config.agents:
            kitseen.note(config, stem, NOW, finds=None if stem == "readers" else MINE)
        row = self.row()
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn("readers's shell finds no `factory`", row)

    def test_the_note_reads_the_bare_factory_on_the_process_s_own_path(self):
        import kitseen
        config = self.config()
        saved = os.environ.get("PATH", "")
        os.environ["PATH"] = os.path.dirname(self.old) + os.pathsep + saved
        try:
            kitseen.note(config, "builders", NOW)
        finally:
            os.environ["PATH"] = saved
        self.assertEqual(kitseen.read(config)["builders"]["finds"], os.path.realpath(self.old))

    def test_a_note_from_before_this_review_has_no_finds_and_is_not_seen(self):
        """A note the fourth review's kit wrote says which kit ran, not what the shell finds: it proves nothing."""
        import kitseen
        config = self.config()
        os.makedirs(os.path.dirname(kitseen.path(config)), exist_ok=True)
        with open(kitseen.path(config), "w") as h:
            json.dump({s: {"t": NOW, "kit": os.path.realpath(KIT), "release": "v20"} for s in config.agents}, h)
        self.assertTrue(self.row().startswith("not seen"), self.row())


class ClockOnTransition(Wd.Watched):
    """The review's p4: readers is stopped (lane idle, a session up, `board idle` not run), an ordinary order and an
    order from the owner's letter on its list; the factory holds to its pace."""
    sessions = True

    def setUp(self):
        super().setUp()
        self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.board.settle(self.vault, NOW)
        self.lane("readers", "idle", session="s1", session_t0=NOW - 3600, last_call=NOW - 3600)

    def test_a_new_order_withheld_later_in_the_hold_keeps_the_clock(self):
        config = self.config()
        T.holding_reading(config, NOW)
        write_letter(config, "readers", "2026-11-30-%s-parser.md" % config.owner_mailbox, config.owner_mailbox,
                     when=NOW - 7200)
        out = []
        for k in range(0, 40):
            if k == 14:         # a second ordinary order reaches readers' list, after the tell of the owner's order
                self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
                self.board.settle(self.vault, NOW + k * MIN)
            out += [(k, w) for s, w in self.turn(NOW + k * MIN).get("loop", []) if s == "readers"]
        lines = [w for _, w in out if w.startswith("not told")]
        self.assertGreaterEqual(len(set(lines)), 2, out)      # the "not told" line is written on each change
        self.assertTrue([k for k, w in out if "on Health" in w], out)


class ShutNotCounted(Wd.Watched):

    def test_the_shut_letter_is_its_own_kind_and_not_counted(self):
        import fleetwatch
        config = self.config()
        before = fleetwatch.reports_today(config, NOW)
        meter(config, {"five_hour": 90, "seven_day": 40}, NOW)
        self.assertTrue(fleetwatch.shut_letter(config, NOW))
        self.assertEqual(fleetwatch.reports_today(config, NOW + 1), before)
        kinds = [e.get("kind") for e in fleetwatch.read_log(config, NOW + 1)]
        self.assertIn("shut_report", kinds)
        self.assertNotIn("report", kinds)

    def test_a_day_at_its_ceiling_still_writes_the_others_after_a_shut_letter(self):
        import fleetwatch
        config = self.config()
        for k in range(config.watch["reports_per_day"] - 1):
            fleetwatch.record(config, {"kind": "report", "to": "x", "t": NOW - 60 + k, "n": 1})
        meter(config, {"five_hour": 90, "seven_day": 40}, NOW)
        self.assertTrue(fleetwatch.shut_letter(config, NOW))
        self.assertEqual(fleetwatch.reports_today(config, NOW + 1), config.watch["reports_per_day"] - 1)


class OwnerNameAndFrom(Wd.Watched):

    def orders(self, config):
        import theloop
        theloop.mail_orders(config, self.board.load(self.vault), NOW + 3600, NOW - 3600)
        return {o.get("letter"): o for o in self.board.load(self.vault).orders.values()}

    def test_a_letter_named_for_the_owner_from_another_is_not_marked(self):
        import theloop
        config = self.config()
        odd = write_letter(config, "readers", "2026-12-08-%s-parser.md" % config.owner_mailbox, "readers")
        o = self.orders(config)[odd]
        self.assertFalse(o.get("owner"), o)
        self.assertFalse(theloop.goes_on(o), o)

    def test_a_letter_named_for_the_owner_and_from_the_owner_is_marked(self):
        import theloop
        config = self.config()
        mine = write_letter(config, "readers", "2026-12-08-%s-parser.md" % config.owner_mailbox, config.owner_mailbox)
        self.assertTrue(theloop.goes_on(self.orders(config)[mine]))


class Words(Wd.Watched):

    def test_the_week_s_reset_is_given_with_its_day(self):
        import fleetwatch
        config = self.config()
        reset = NOW + 3 * 86400                 # meter's week resets three days on
        meter(config, {"five_hour": 95, "seven_day": 90}, NOW)
        self.assertTrue(fleetwatch.shut_letter(config, NOW))
        box = os.path.join(config.correspondence, config.owner_mailbox)
        with open(os.path.join(box, sorted(os.listdir(box))[-1])) as h:
            text = h.read()
        self.assertIn("resets on %s" % fleetwatch.day_clock_text(config, reset), text)
        days = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        self.assertTrue(any("resets on %s " % d in text for d in days), text)


class RefusalNamesTheFile(unittest.TestCase):

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-fifth-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.local, self.other = another_factory(self.home, self.tmp)
        self.env = {"HOME": self.home, "SHELL": "/bin/bash", "PATH": "/usr/bin:/bin", "TERM": "dumb"}

    def write(self, name, text):
        with open(os.path.join(self.home, name), "w") as h:
            h.write(text)

    def problem(self):
        import own_factory
        return own_factory.problem(BIN, self.env)

    def test_a_line_in_profile_sourced_by_bash_profile_names_profile(self):
        self.write(".bash_profile", '[ -f "$HOME/.profile" ] && . "$HOME/.profile"\n')
        self.write(".profile", 'PATH="$HOME/.local/bin:$PATH"\n')
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertIn("a line in %s puts" % os.path.join(self.home, ".profile"), why)

    def test_with_no_bashrc_the_refusal_does_not_mention_it(self):
        self.write(".profile", 'PATH="$HOME/.local/bin:$PATH"\n')
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertNotIn(".bashrc", why)

    def test_a_line_in_bashrc_still_names_bashrc(self):
        rc(self.home, 'PATH="$HOME/.local/bin:$PATH"\n')
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertIn("a line in %s puts" % os.path.join(self.home, ".bashrc"), why)


class RehearsalGate(unittest.TestCase):

    def test_make_writes_a_short_lead_and_resume_into_its_own_factory_toml(self):
        import rehearsal
        import tomllib
        sys.path[:0] = [os.path.join(KIT, "hooks")]
        from factory_config import DEFAULTS
        text = rehearsal.settings_text("rehearsal-", 8776, "/nowhere", DEFAULTS["ops"]["dispatch_dir"])
        gate = tomllib.loads(text)["gate"]
        self.assertLess(gate["pace_lead"], DEFAULTS["gate"]["pace_lead"])
        self.assertLess(gate["pace_resume"], DEFAULTS["gate"]["pace_resume"])
        self.assertNotIn("threshold", gate)     # the ceiling is the default's (see rehearsal.gate_settings)


if __name__ == "__main__":
    unittest.main()
