#!/usr/bin/env python3
"""v18.4 (K2): a rerun window for one exact command. When the owner runs a request he may also allow it again for a
while: until the window closes, a new request from the same sender whose block, folder and user are byte for byte the
same runs at the watcher's next pass, unasked, and its letter says so.

  same      the same block, folder, user and sender: run at the pass, the letter says "ran by rerun window"
  differs   one changed byte, another folder, another sender: the usual wait; the name, task and purpose may differ
  closes    after runs.rerun_max runs, after runs.rerun_minutes, at the first non-zero exit
  never     a block that calls sudo, or a user other than the owner's, is never offered one
  ordered   a request held by after: is not run by its window
  asked     `factory run <id> --again` opens one after a clean run; the console asks the same question

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_rerun.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402

LOOK = "ls\necho looked\n"


class Window(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        for key, value in self.env().items():
            if os.environ.get(key) != value:
                self.addCleanup(os.environ.__setitem__, key, os.environ[key]) if key in os.environ else \
                    self.addCleanup(os.environ.pop, key, None)
                os.environ[key] = value
        import fleetlib
        fleetlib._CONFIG = None                   # read once per process: this test's factory.toml
        self.addCleanup(setattr, fleetlib, "_CONFIG", None)

    def settings(self, text):
        with open(self.toml, "a") as h:
            h.write("\n[runs]\n" + text)
        import fleetlib
        fleetlib._CONFIG = None

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def first(self, block=LOOK, cwd=None, slug="look-once"):
        rid, _ = self.file(T.request(cwd=cwd or self.P("builders"), user=self.user, block=block), slug=slug)
        code, out = self.factory("run", rid, "--again", answers="y\n")
        return rid, code, out

    def again(self, block=LOOK, cwd=None, sender="builders", slug="look-again", user=None, extra="", purpose=None):
        kw = {} if purpose is None else {"purpose": purpose}
        return self.file(T.request(cwd=cwd or self.P("builders"), user=user or self.user, block=block, sender=sender,
                                   extra=extra, **kw), sender=sender, slug=slug)[0]

    def unasked(self, now=None):
        import standing
        return dict(standing.unasked_pass(self.config(), now or time.time()))

    def handled(self, rid):
        return os.path.exists(self.P("correspondence/runs/handled/%s.md" % rid))

    def by(self, rid):
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            return h.read()

    # ------------------------------------------------------------------ same
    def test_the_same_block_runs_unasked_inside_the_window(self):
        _, code, out = self.first()
        self.assertEqual(code, 0, out)
        self.assertIn("rerun window", out)
        rid = self.again(purpose="look again, another purpose")
        got = self.unasked()
        self.assertIn(rid, got)
        self.assertTrue(self.handled(rid))
        verdict = self.by(rid)
        self.assertIn("ran, exit 0", verdict)
        self.assertIn("rerun window", verdict)
        letter = [n for n in self.mailbox("builders") if "look-again" in n][-1]
        with open(self.P("correspondence/builders/" + letter)) as h:
            self.assertIn("ran by rerun window", h.read())

    # ------------------------------------------------------------------ differs
    def test_one_changed_byte_waits(self):
        self.first()
        rid = self.again(block=LOOK.replace("looked", "lookeD"))
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(rid))

    def test_another_folder_or_sender_waits(self):
        self.first()
        os.makedirs(self.P("readers"), exist_ok=True)
        a = self.again(cwd=self.P("readers"), slug="look-there")
        b = self.again(sender="readers", slug="look-theirs")
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(a) or self.handled(b))

    # ------------------------------------------------------------------ closes
    def test_the_count_closes_it(self):
        self.settings("rerun_max = 2\n")
        self.first()
        ids = [self.again(slug="look-%d" % n) for n in range(1, 4)]
        self.unasked()
        self.assertEqual([self.handled(i) for i in ids], [True, True, False])

    def test_the_time_closes_it(self):
        self.settings("rerun_minutes = 5\n")
        self.first()
        rid = self.again()
        self.assertEqual(self.unasked(time.time() + 6 * 60), {})
        self.assertFalse(self.handled(rid))

    def test_a_failure_closes_it(self):
        flag = self.P("builders/flag")
        open(flag, "w").close()
        block = "test -e flag\n"
        self.first(block=block)
        os.remove(flag)
        bad = self.again(block=block, slug="check-1")
        self.unasked()
        self.assertIn("ran, exit 1", self.by(bad))
        open(flag, "w").close()
        later = self.again(block=block, slug="check-2")
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(later))

    # ------------------------------------------------------------------ never
    def test_a_sudo_block_is_never_offered_one(self):
        block = "sudo -n true || echo no\n"
        _, code, out = self.first(block=block)
        self.assertNotIn("rerun window open", out)
        self.assertIn("no rerun window", out)
        rid = self.again(block=block)
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(rid))

    def test_nothing_is_open_at_first(self):
        rid = self.again()
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(rid))

    # ------------------------------------------------------------------ ordered
    def test_after_is_honoured(self):
        self.first()
        waiting = self.again(block="echo other\n", slug="other-thing")
        rid = self.again(slug="look-after", extra="after: %s\n" % waiting)
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled(rid))

    # ------------------------------------------------------------------ the watcher's pass runs it
    def test_the_runs_pass_runs_it(self):
        self.first()
        rid = self.again()
        import fleetwatch
        got = dict(fleetwatch.runs_pass(self.config(), time.time()))
        self.assertIn(rid, got)
        self.assertTrue(self.handled(rid))


import test_fleetconsole as C  # noqa: E402


class TheConsoleAsks(T.Console):
    """After a clean run, the console asks in the ordinary terminal whether to allow it again; yes opens a window."""
    in_process = C.UnderAPty.in_process

    def setUp(self):
        super().setUp()
        self.first, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, block=LOOK), slug="a-first")

    def carry(self, answer):
        return self.in_process(
            "asked = []\n"
            "st = fleetconsole.State(owner='x')\nfleetconsole.poll(config, st)\n"
            "e = fleetconsole.entry_of(st, %r)\n"
            "fleetconsole.carry_out(config, st, ('run', e['id'], e['fingerprint']), leave=lambda: None, back=lambda: None,"
            " wait=lambda: None, ask=lambda q: (asked.append(q), %r)[1])\n"
            "print('ASKED', asked)\nimport standing\nprint('OPEN', len(standing.open_windows(config)))\n"
            % (self.first, answer))

    def test_yes_opens_one(self):
        out = self.carry(True)
        self.assertIn("Allow this exact block again", out)
        self.assertIn("OPEN 1", out)

    def test_no_opens_none(self):
        out = self.carry(False)
        self.assertIn("Allow this exact block again", out)
        self.assertIn("OPEN 0", out)


class Defaults(unittest.TestCase):
    def test_the_two_settings(self):
        sys.path.insert(0, os.path.join(T.KIT, "hooks"))
        import factory_config
        self.assertEqual(factory_config.DEFAULTS["runs"]["rerun_minutes"], 60)
        self.assertEqual(factory_config.DEFAULTS["runs"]["rerun_max"], 10)


if __name__ == "__main__":
    unittest.main()
