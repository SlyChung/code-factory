#!/usr/bin/env python3
"""v20.3 (K1): a line the kit types is submitted, or the kit knows it was not.

On v20.2 the kit sent a line's text and its Enter in two calls with nothing between, and the start line straight behind
`/clear`. A session that takes fast input as a paste turns that Enter into a new line: the first factory's boxes held
`/clear` and the start line, unsent, and the loop recorded the agents told. These tests run a stand-in session
(standin_cli.py) in a real tmux pane, on a tmux server of the test's own, that behaves as the fault does: an Enter
within a set time of text is a new line; input sent while it clears is dropped.

  fifty       50 lines sent, 50 submitted, each once
  clear       /clear and the start line arrive as two submissions, the second after the new session
  left        a box left holding the kit's line gets its Enter, and the loop records it told; the install's catch-up
              sends one line left unsent and empties /clear run together with the line after it
  never       a session that never submits is named on Health after the bound and is not typed into without end
  typing      someone's text in the box, or a client attached and typing: nothing is sent
  halt        under a halt nothing is sent
  one sender  `send-keys` appears in no file of the kit but typist.py

    python3 -m unittest discover -s bin/tests -p 'test_v20_3_typist.py'
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN
STANDIN = os.path.join(HERE, "standin_cli.py")
RECORD = os.path.join(KIT, "hooks", "permission_record", "record.py")
PAUSE = 0.25                   # the kit's pause in these tests; the stand-in's paste window is 0.1 s
HAVE_TMUX = shutil.which("tmux") is not None


def claude(root):
    """v21.8 (K2): the stand-in under the CLI's name, which is how the kit tells that claude runs in a session."""
    path = os.path.join(root, "standin", "claude")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(STANDIN, path)
    return path


@unittest.skipUnless(HAVE_TMUX, "tmux is not installed")
class Pane(L.Loop):
    """The loop's fixture with real tmux sessions running the stand-in for the agents the test starts."""

    def setUp(self):
        super().setUp()
        self.write_config(
            '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
            '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n'
            '\n[launcher]\nenter_pause_seconds = %s\nclear_seen_seconds = 5\n'
            '\n[drain]\nstate_dir = "%s/drain"\n' % (PAUSE, self.root))
        self.sock = tempfile.mkdtemp(prefix="tx", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.sock, ignore_errors=True)
        saved = {k: os.environ.get(k) for k in ("TMUX_TMPDIR", "TMUX")}

        def restore():
            subprocess.run(["tmux", "kill-server"], capture_output=True)
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ["TMUX_TMPDIR"] = self.sock
        os.environ.pop("TMUX", None)
        self.logs = {}
        from unittest import mock                  # the usage gate open and no pace hold, unless a test says so
        import fleetwatch
        for name in ("gate_is_shut", "pace_holds"):
            patch = mock.patch.object(fleetwatch, name, lambda config, now=None: False)
            patch.start()
            self.addCleanup(patch.stop)

    def standin(self, stem, never=False, hook=True, paste_ms=100, collapse=0):
        session = self.config().session(stem)
        log = os.path.join(self.root, "standin-%s.jsonl" % stem)
        self.logs[stem] = log
        cmd = [sys.executable, claude(self.root), "--log", log, "--paste-ms", str(paste_ms), "--clear-ms", "600"]
        if never:
            cmd.append("--never")
        if collapse:
            cmd += ["--collapse", str(collapse)]
        if hook:
            cmd += ["--hook", "%s %s --config %s %s" % (sys.executable, RECORD, self.toml, stem)]
        r = subprocess.run(["tmux", "new-session", "-d", "-s", session, "-x", "150", "-y", "40"] + cmd,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.wait_for(lambda: "─" in self.pane(stem))
        return session

    def pane(self, stem):
        return subprocess.run(["tmux", "capture-pane", "-p", "-t", self.config().session(stem) + ":"],
                              capture_output=True, text=True).stdout

    def box(self, stem):
        import typist
        return typist.box(subprocess.run(["tmux", "capture-pane", "-e", "-J", "-p", "-t", self.config().session(stem) + ":"],
                                         capture_output=True, text=True).stdout)

    def wait_for(self, check, seconds=5.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return True
            time.sleep(0.05)
        return check()

    def submitted(self, stem):
        try:
            with open(self.logs[stem]) as h:
                return [json.loads(ln) for ln in h if ln.strip()]
        except OSError:
            return []

    def texts(self, stem):
        return [e["text"] for e in self.submitted(stem) if "text" in e]

    def as_v20_2(self, stem, *lines):
        """Type as v20.2 did: each line's text and its Enter in two calls with nothing between."""
        target = self.config().session(stem) + ":"
        for ln in lines:
            subprocess.run(["tmux", "send-keys", "-t", target, "-l", ln])
            subprocess.run(["tmux", "send-keys", "-t", target, "Enter"])
        time.sleep(0.3)

    def lanes(self, now):
        return {s: {"state": "idle", "context_tokens": None, "last_call": now, "subs_running": 0} for s in self.up}

    def pass_(self, now):
        return self.loop_mod().loop_pass(self.config(), now, running=lambda stem: stem in self.up,
                                         lanes=self.lanes(now), start=lambda stem, line: None,
                                         gate_shut=lambda: False, holding=lambda: False)

    def loop_mod(self):
        import theloop
        return theloop


class TheFault(Pane):
    def test_the_stand_in_shows_the_fault_v20_2_typed_into(self):
        """The control: typed as v20.2 typed, /clear and the start line sit in the box, unsent."""
        self.standin("builders")
        start = self.loop_mod().start_line(self.config(), "builders")
        self.as_v20_2("builders", "/clear", start)
        self.assertEqual(self.texts("builders"), [])
        self.assertEqual(self.box("builders"), "/clear\n" + start)


class Fifty(Pane):
    def test_fifty_lines_sent_fifty_submitted_each_once(self):
        self.standin("builders")
        config = self.config()
        lines = ["line %02d of fifty, the kit's words" % i for i in range(50)]
        got = [self.loop_mod().tmux_send(config, "builders", ln) for ln in lines]
        self.assertTrue(self.wait_for(lambda: len(self.texts("builders")) >= 50))
        self.assertEqual(self.texts("builders"), lines)
        self.assertEqual([g[0] if g else None for g in got], ["submitted"] * 50)


class ClearThenStart(Pane):
    def test_clear_and_the_start_line_arrive_as_two_submissions_the_second_after_the_new_session(self):
        self.standin("builders")
        self.pass_(NOW)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        out = self.pass_(NOW + MIN)
        start = self.loop_mod().start_line(self.config(), "builders")
        self.assertTrue(self.wait_for(lambda: len(self.texts("builders")) >= 2), out)
        got = self.submitted("builders")
        self.assertEqual([e.get("text", "session") for e in got], ["/clear", "session", start], got)
        self.assertGreater(got[2]["t"], got[1]["t"], "the start line after the new session")

    def test_a_new_session_not_seen_gets_no_start_line_until_it_is(self):
        self.standin("builders", hook=False)        # the kit sees no SessionStart
        self.pass_(NOW)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.pass_(NOW + MIN)
        time.sleep(1.0)
        self.assertEqual(self.texts("builders"), ["/clear"], "no start line behind /clear")
        st = self.loop_mod().read_state(self.config())
        self.assertIn("builders", st.get("starts_owed") or {})
        import typist
        stamp = typist.session_stamp(self.config(), "builders")
        os.makedirs(os.path.dirname(stamp), exist_ok=True)
        open(stamp, "a").close()                    # the session is seen
        self.pass_(NOW + 2 * MIN)
        start = self.loop_mod().start_line(self.config(), "builders")
        self.assertTrue(self.wait_for(lambda: len(self.texts("builders")) >= 2))
        self.assertEqual(self.texts("builders"), ["/clear", start])
        self.assertNotIn("builders", self.loop_mod().read_state(self.config()).get("starts_owed") or {})


class LeftInTheBox(Pane):
    def test_a_box_left_holding_the_kit_s_line_gets_its_enter_and_the_loop_records_it_told(self):
        self.standin("builders", hook=False)
        self.pass_(NOW)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.pass_(NOW + MIN)                         # /clear went in; the new session not yet seen
        start = self.loop_mod().start_line(self.config(), "builders")
        import typist
        stamp = typist.session_stamp(self.config(), "builders")
        os.makedirs(os.path.dirname(stamp), exist_ok=True)
        open(stamp, "a").close()
        self.as_v20_2("builders", start)             # the line in the box, its Enter a new line
        self.assertEqual(self.texts("builders"), ["/clear"])
        out = self.pass_(NOW + 2 * MIN)
        self.assertTrue(self.wait_for(lambda: len(self.texts("builders")) >= 2))
        self.assertEqual(self.texts("builders"), ["/clear", start + "\n"], "its Enter; the text typed once")
        self.assertIn(("builders", "told its start line"), [(s, w.split(":")[0]) for s, w in out])
        self.assertNotIn("builders", self.loop_mod().read_state(self.config()).get("starts_owed") or {})

    def test_the_catch_up_sends_one_line_left_unsent_and_empties_clear_run_together(self):
        self.standin("builders")
        self.standin("readers")
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.as_v20_2("builders", line)
        self.as_v20_2("readers", "/clear", self.loop_mod().start_line(config, "readers"))
        import typist
        self.assertEqual(typist.settle(config, "builders")[0], "sent")
        self.assertEqual(typist.settle(config, "readers")[0], "emptied")
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        self.assertEqual(self.texts("builders"), [line + "\n"])
        self.assertEqual(self.texts("readers"), [], "nothing of /clear run together is sent")
        self.assertEqual(self.box("readers"), "")
        self.assertEqual((typist.settle(config, "builders")[0], typist.settle(config, "readers")[0]), ("", ""),
                         "run twice, it tells no agent twice")
        self.assertEqual(self.texts("builders"), [line + "\n"])


class Never(Pane):
    def test_a_session_that_never_submits_is_named_after_the_bound_and_not_typed_into_without_end(self):
        self.standin("builders", never=True)
        config = self.config()
        line = "builders, a line that will not go in"
        got = self.loop_mod().tmux_send(config, "builders", line)
        self.assertEqual(got[0], "held")
        import floor
        import typist
        for k in (3, 6, 9, 12, 15, 18):
            typist.send(config, "builders", line, "tell", now=NOW + k * MIN)
        self.assertEqual(self.texts("builders"), [])
        self.assertEqual(norm(self.box("builders")), line, "the text typed once")
        found = [f for f in floor.findings(config) if (f.get("cause") or {}).get("kind") == "unsent"]
        self.assertEqual(len(found), 1, found)
        self.assertIn("has not gone in", found[0]["what"])
        before = self.pane("builders")
        got = typist.send(config, "builders", "another line", "tell", now=NOW + 30 * MIN)
        self.assertNotEqual(got[0], "submitted")
        self.assertNotIn("another line", self.pane("builders"))
        self.assertEqual(norm(self.box("builders")), line)
        self.assertTrue(before)

    def test_the_finding_is_red_and_kept_only_while_that_line_stays_unsent(self):
        self.standin("builders", never=True)
        config = self.config()
        import floor
        import typist
        typist.send(config, "builders", "builders, the first line", "tell", now=NOW)
        typist.send(config, "builders", "builders, the first line", "tell", now=NOW + 15 * MIN)
        found = [f for f in floor.findings(config) if floor.finding_kind(f) == "unsent"]
        self.assertEqual(len(found), 1, found)
        self.assertIn("unsent", floor.RED_FINDINGS)
        floor.clear_findings(config, NOW + 16 * MIN)
        self.assertEqual(len([f for f in floor.findings(config) if floor.finding_kind(f) == "unsent"]), 1)
        typist.write_ledger(config, "builders", {})        # the line went in, as the next read of the box finds
        floor.clear_findings(config, NOW + 17 * MIN)
        self.assertEqual([f for f in floor.findings(config) if floor.finding_kind(f) == "unsent"], [])


class SomeoneThere(Pane):
    def test_someone_s_text_in_the_box_is_left_and_nothing_is_sent(self):
        self.standin("builders")
        target = self.config().session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", "the owner is typing"])
        time.sleep(0.3)
        got = self.loop_mod().tmux_send(self.config(), "builders", "a line of the kit's")
        self.assertEqual(got[0], "busy")
        self.assertEqual(self.box("builders"), "the owner is typing")
        self.assertEqual(self.texts("builders"), [])

    def test_a_client_attached_and_typing_gets_nothing(self):
        session = self.standin("builders")
        client = subprocess.Popen(["tmux", "-C", "attach", "-t", session], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (client.kill(), client.wait()))
        self.assertTrue(self.wait_for(lambda: subprocess.run(["tmux", "list-clients", "-t", session],
                                                             capture_output=True, text=True).stdout.strip()))
        got = self.loop_mod().tmux_send(self.config(), "builders", "a line of the kit's")
        self.assertEqual(got[0], "busy")
        self.assertEqual(self.box("builders"), "")
        self.assertEqual(self.texts("builders"), [])


class Halted(Pane):
    def test_under_a_halt_nothing_is_sent(self):
        self.standin("builders")
        import halt
        config = self.config()
        os.makedirs(halt.folder(config), exist_ok=True)
        with open(halt.path(config), "w") as h:
            h.write(json.dumps({"since": halt.iso(time.time()), "why": "a test", "now": False}))
        got = self.loop_mod().tmux_send(config, "builders", "a line of the kit's")
        self.assertEqual(got[0], "halted")
        import typist
        self.assertEqual(typist.settle(config, "builders")[0], "")
        time.sleep(0.3)
        self.assertEqual(self.box("builders"), "")
        self.assertEqual(self.texts("builders"), [])


def norm(text):
    return " ".join((text or "").split())


class TheBox(unittest.TestCase):
    """The box as the CLI draws it (v2.1.351, read in a tmux pane with capture-pane -e, 2026-12-17)."""
    RULE = "\x1b[38;5;244m" + "─" * 40 + "\x1b[39m"

    def read(self, *rows):
        import typist
        return typist.box("\n".join(["transcript", self.RULE] + list(rows) + [self.RULE, "  footer"]))

    def test_an_empty_box_with_its_hint_is_empty(self):
        self.assertEqual(self.read("\x1b[39m❯\xa0\x1b[7mO\x1b[0;2mnce fixed, resend your message\x1b[0m"), "")
        self.assertEqual(self.read("\x1b[39m❯\xa0\x1b[7m \x1b[0m"), "")

    def test_typed_text_and_a_slash_command_are_text(self):
        self.assertEqual(self.read("\x1b[39m❯\xa0typed text here\x1b[7m \x1b[0m"), "typed text here")
        self.assertEqual(self.read("\x1b[39m❯\xa0\x1b[38;5;153m/clear\x1b[7m\x1b[39m \x1b[0m"), "/clear")

    def test_two_lines(self):
        self.assertEqual(self.read("❯ /clear", "  Your session is clear."), "/clear\nYour session is clear.")

    def test_no_box_is_none(self):
        import typist
        self.assertIsNone(typist.box("$ \n"))
        self.assertIsNone(typist.box(None))


class Review53(Pane):
    """The review of #53: the sender's own faults."""

    def left(self, stem, text):
        """The kit's line left in the box, unsent, as the ledger names it."""
        import typist
        target = self.config().session(stem) + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", text])
        self.assertTrue(self.wait_for(lambda: norm(self.box(stem)) == norm(text)))
        time.sleep(0.3)                             # left there earlier, not inside the paste window
        typist.write_ledger(self.config(), stem, {"unsent": {"kind": "tell", "outcome": "held", "since": NOW,
                                                             "hash": typist.digest(text), "named": False}})

    def test_the_ledger_names_the_line_left_in_the_box_not_the_one_that_was_not_typed(self):
        import typist
        self.standin("builders", never=True)
        config = self.config()
        poke = "a letter from the floor: one the kit's own line list does not know"
        self.left("builders", poke)
        got = typist.send(config, "builders", "/clear", "clear", now=NOW + MIN)
        self.assertEqual(got[0], "held")
        self.assertEqual(typist.read_ledger(config, "builders")["unsent"]["hash"], typist.digest(poke))
        self.assertEqual(norm(self.box("builders")), norm(poke), "/clear never typed behind it")

    def test_a_leftover_line_that_goes_in_is_not_followed_by_the_next_in_the_same_breath(self):
        import typist
        self.standin("builders")
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        got = typist.send(config, "builders", "/clear", "clear", now=NOW + MIN)
        self.assertNotEqual(got[0], "submitted", got)
        time.sleep(0.5)
        self.assertEqual([norm(t) for t in self.texts("builders")], [norm(line)], "the leftover went in; /clear waits")
        self.assertNotIn("unsent", typist.read_ledger(config, "builders"))

    def test_a_bare_clear_left_in_the_box_is_emptied_and_owed_not_sent_unannounced(self):
        """The second round on #53: a /clear settle sent would clear the session with the loop none the wiser."""
        import typist
        self.standin("builders")
        self.left("builders", "/clear")
        self.assertEqual(typist.settle(self.config(), "builders")[0], "emptied")
        self.assertEqual(self.texts("builders"), [])

    def test_a_long_line_the_box_collapsed_is_still_the_kit_s(self):
        import typist
        self.standin("builders", never=True, collapse=40)
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.assertEqual(typist.send(config, "builders", line, "tell", now=NOW)[0], "held")
        self.assertIn("[Pasted text", self.pane("builders"))
        got = typist.send(config, "builders", line, "tell", now=NOW + MIN)
        self.assertEqual(got[0], "held", "its own line, given its Enter again, not someone else's text")
        self.assertEqual(typist.settle(config, "builders")[1], "the kit's own line would not go in")

    def test_factory_down_s_exit_goes_in_with_the_owner_attached(self):
        import typist
        session = self.standin("builders")
        client = subprocess.Popen(["tmux", "-C", "attach", "-t", session], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (client.kill(), client.wait()))
        self.assertTrue(self.wait_for(lambda: subprocess.run(["tmux", "list-clients", "-t", session],
                                                             capture_output=True, text=True).stdout.strip()))
        self.assertEqual(typist.main(["line", session + ":", "/exit"]), 0)
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        self.assertEqual(self.texts("builders"), ["/exit"])

    def test_the_pass_puts_no_box_right_with_the_gate_shut_or_the_turn_running(self):
        self.standin("builders")
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        theloop = self.loop_mod()
        theloop.loop_pass(self.config(), NOW, running=lambda stem: stem in self.up, lanes=self.lanes(NOW),
                          start=lambda stem, ln: None, gate_shut=lambda: True, holding=lambda: False)
        working = {s: dict(v, state="working", last_call=NOW + MIN) for s, v in self.lanes(NOW + MIN).items()}
        theloop.loop_pass(self.config(), NOW + MIN, running=lambda stem: stem in self.up, lanes=working,
                          start=lambda stem, ln: None, gate_shut=lambda: False, holding=lambda: False)
        time.sleep(0.4)
        self.assertEqual(self.texts("builders"), [])
        self.assertEqual(norm(self.box("builders")), norm(line))

    def test_a_clear_owed_with_no_line_keeps_it_when_its_box_is_emptied(self):
        self.standin("builders")
        theloop = self.loop_mod()
        config = self.config()
        self.pass_(NOW)
        st = theloop.read_state(config)
        st.setdefault("clears_owed", {})["builders"] = {"why": "idle after housekeeping", "line": False, "since": NOW}
        theloop.write_state(config, st)
        target = config.session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", "/clear"])
        subprocess.run(["tmux", "send-keys", "-t", target, "Enter"])  # a new line in the paste window
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", theloop.start_line(config, "builders")])
        time.sleep(0.3)
        self.pass_(NOW + MIN)
        time.sleep(1.0)
        self.assertEqual(self.texts("builders"), ["/clear"], "the idle clear, and no start line behind it")


class Review53Second(Pane):
    """The second round of the review of #53."""
    left = Review53.left

    def test_the_owner_s_long_paste_is_never_taken_for_the_kit_s_line(self):
        import typist
        self.standin("builders", never=True, collapse=40)
        config = self.config()
        typist.write_ledger(config, "builders", {"unsent": {"kind": "tell", "outcome": "held", "since": NOW,
                                                            "hash": typist.digest("a short kit line"), "named": False}})
        target = config.session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", "the owner's own long draft, pasted, half written"])
        time.sleep(0.3)
        self.assertIn("[Pasted text", self.pane("builders"))
        self.assertEqual(typist.send(config, "builders", "/clear", "clear", now=NOW + MIN)[0], "busy")
        self.assertEqual(typist.settle(config, "builders")[0], "left")
        self.assertIn("[Pasted text", self.pane("builders"), "no Enter, nothing typed behind it")

    def test_the_ledger_names_the_line_in_the_box_when_none_was_pending(self):
        import typist
        self.standin("builders", never=True)
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        target = config.session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", line])
        time.sleep(0.3)
        self.assertEqual(typist.send(config, "builders", line, "tell", now=NOW)[0], "held")
        self.assertEqual(typist.read_ledger(config, "builders")["unsent"]["hash"], typist.digest(line))

    def test_a_named_leftover_that_goes_in_is_not_followed_in_the_same_breath(self):
        import typist
        self.standin("builders")
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        led = typist.read_ledger(config, "builders")
        led["unsent"]["named"] = True
        typist.write_ledger(config, "builders", led)
        got = typist.send(config, "builders", "/clear", "clear", now=NOW + MIN)
        self.assertEqual(got[0], "waits", got)
        time.sleep(0.5)
        self.assertEqual([norm(t) for t in self.texts("builders")], [norm(line)])

    def test_a_clear_under_a_shut_gate_gives_no_enter_to_a_line_left_in_the_box(self):
        self.standin("builders")
        theloop, config = self.loop_mod(), self.config()
        self.pass_(NOW)
        line = theloop.OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        st = theloop.read_state(config)
        st.setdefault("clears_owed", {})["builders"] = {"why": "owed", "line": True, "since": NOW}
        theloop.write_state(config, st)
        theloop.loop_pass(config, NOW + MIN, running=lambda stem: stem in self.up, lanes=self.lanes(NOW + MIN),
                          start=lambda stem, ln: None, gate_shut=lambda: True, holding=lambda: False)
        time.sleep(0.4)
        self.assertNotIn(norm(line), [norm(t) for t in self.texts("builders")], "the leftover gets no Enter")
        self.assertEqual(self.texts("builders")[:1], ["/clear"], "the third round on #53: emptied, the clear goes in")

    def test_a_poke_behind_a_leftover_still_goes_in(self):
        """A one-shot sender (a poke, the handoff note's request) has no next pass: its line follows the leftover."""
        import fleetagent
        self.standin("builders")
        config = self.config()
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        got = fleetagent.poke(config, "builders", None, "/a/letter.md")
        self.assertTrue(got.startswith("poked"), got)
        self.assertTrue(self.wait_for(lambda: len(self.texts("builders")) >= 2))
        self.assertEqual([norm(t) for t in self.texts("builders")], [norm(line), "New mail: /a/letter.md"])


class Review53Third(Pane):
    """The third round of the review of #53."""
    left = Review53.left

    def test_a_poke_never_enters_a_clear_left_in_the_box(self):
        import fleetagent
        import typist
        self.standin("builders")
        self.left("builders", "/clear")
        got = fleetagent.poke(self.config(), "builders", None, "/a/letter.md")
        self.assertTrue(got.startswith("poke owed"), got)   # the fourth round: only the loop puts a /clear right
        time.sleep(0.3)
        self.assertEqual(self.texts("builders"), [], "the /clear never sent by a poke")
        self.assertEqual(self.box("builders"), "/clear")
        self.assertIn("unsent", typist.read_ledger(self.config(), "builders"))

    def test_a_poke_under_a_shut_gate_gives_no_enter_to_a_line_left_in_the_box(self):
        from unittest import mock
        import fleetagent
        import fleetwatch
        self.standin("builders")
        line = self.loop_mod().OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        with mock.patch.object(fleetwatch, "gate_is_shut", lambda config, now=None: True):
            got = fleetagent.poke(self.config(), "builders", None, "/a/letter.md")
        self.assertTrue(got.startswith("poked"), got)
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        time.sleep(0.3)
        self.assertEqual(self.texts("builders"), ["New mail: /a/letter.md"], "the leftover emptied, never sent")

    def test_under_a_hold_a_clear_still_goes_in_past_a_line_left_in_the_box(self):
        self.standin("builders")
        theloop, config = self.loop_mod(), self.config()
        self.pass_(NOW)
        line = theloop.OPEN_LINE % (self.other, "p1-t2-builders", "builders")
        self.left("builders", line)
        st = theloop.read_state(config)
        st.setdefault("clears_owed", {})["builders"] = {"why": "owed", "line": False, "since": NOW}
        theloop.write_state(config, st)
        theloop.loop_pass(config, NOW + MIN, running=lambda stem: stem in self.up, lanes=self.lanes(NOW + MIN),
                          start=lambda stem, ln: None, gate_shut=lambda: False, holding=lambda: True)
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        self.assertEqual(self.texts("builders"), ["/clear"])


class Review53Fourth(Pane):
    """The fourth round of the review of #53."""

    def test_a_paste_left_in_the_box_is_never_emptied_under_a_shut_gate(self):
        from unittest import mock
        import fleetagent
        import fleetwatch
        import typist
        self.standin("builders", collapse=40)
        config = self.config()
        target = config.session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", "the owner's own long draft, pasted, half written"])
        time.sleep(0.3)
        typist.write_ledger(config, "builders", {"unsent": {"kind": "tell", "outcome": "held", "since": NOW,
                                                            "hash": typist.digest("a long kit line"), "pasted": True,
                                                            "named": False}})
        with mock.patch.object(fleetwatch, "gate_is_shut", lambda config, now=None: True):
            got = fleetagent.poke(config, "builders", None, "/a/letter.md")
        self.assertTrue(got.startswith("poke owed"), got)
        time.sleep(0.3)
        self.assertIn("[Pasted text", self.pane("builders"), "the paste kept: it may be the owner's")
        self.assertEqual(self.texts("builders"), [])


class Review53Fifth(Pane):
    """The fifth round of the review of #53."""
    left = Review53.left

    def test_a_line_turned_away_keeps_the_ledger_s_own_entry(self):
        import fleetagent
        import typist
        self.standin("builders")
        config = self.config()
        self.left("builders", "/clear")
        led = typist.read_ledger(config, "builders")
        led["unsent"]["kind"] = "clear"
        typist.write_ledger(config, "builders", led)
        fleetagent.poke(config, "builders", None, "/a/letter.md")
        got = typist.read_ledger(config, "builders")["unsent"]
        self.assertEqual((got["kind"], got["since"]), ("clear", NOW), "its clock runs from the /clear")

    def test_a_clear_the_ledger_does_not_name_is_left_alone_too(self):
        import fleetagent
        import typist
        self.standin("builders")
        config = self.config()
        target = config.session("builders") + ":"
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", "/clear"])
        time.sleep(0.3)
        got = fleetagent.poke(config, "builders", None, "/a/letter.md")
        self.assertTrue(got.startswith("poke owed"), got)
        time.sleep(0.3)
        self.assertEqual(self.box("builders"), "/clear")
        self.assertEqual(self.texts("builders"), [])

    def test_under_a_shut_gate_the_pass_empties_a_clear_left_in_the_box_and_owes_it(self):
        self.standin("builders")
        theloop, config = self.loop_mod(), self.config()
        self.pass_(NOW)
        self.left("builders", "/clear")
        theloop.loop_pass(config, NOW + MIN, running=lambda stem: stem in self.up, lanes=self.lanes(NOW + MIN),
                          start=lambda stem, ln: None, gate_shut=lambda: True, holding=lambda: False)
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        self.assertEqual(self.texts("builders")[0], "/clear", "the box emptied, then the loop's own clear")
        self.assertIn("builders", theloop.read_state(config).get("clear_checks") or {}, "a clear the loop knows of")


class Review53Sixth(Pane):
    """The sixth round of the review of #53."""
    left = Review53.left

    def test_factory_down_s_exit_goes_in_over_a_clear_left_in_the_box(self):
        import typist
        session = self.standin("builders")
        self.left("builders", "/clear")
        self.assertEqual(typist.main(["line", session + ":", "/exit"]), 0)
        self.assertTrue(self.wait_for(lambda: self.texts("builders")))
        self.assertEqual(self.texts("builders"), ["/exit"], "the box emptied, then the owner's /exit")


class Review53Loop(L.Loop):
    """The review of #53: the loop's own faults, with the test's own send."""

    def test_a_go_on_line_that_did_not_go_in_after_a_resume_is_tried_again(self):
        from unittest import mock
        theloop, config = self.loop, self.config()
        import board
        rec = board.load(self.vault)
        lanes = {s: {"state": "idle", "context_tokens": None, "last_call": NOW, "subs_running": 0} for s in self.up}
        state, sent = {}, []
        with mock.patch.object(theloop.halt, "last_resumed", lambda c: "2026-12-17T01:00:00+00:00"):
            theloop.resume_tells(config, rec, state, lanes, lambda s: True, lambda: False,
                                 lambda s, k: ("busy", "the owner is typing"), set(), set(), NOW)
            theloop.resume_tells(config, rec, state, lanes, lambda s: True, lambda: False,
                                 lambda s, k: sent.append((s, k)) or ("submitted", ""), set(), set(), NOW + MIN)
        self.assertEqual([s for s, _ in sent], ["builders"])

    def test_after_a_resume_only_the_tells_that_did_not_go_in_are_owed(self):
        from unittest import mock
        theloop, config = self.loop, self.config()
        import board
        rec = board.load(self.vault)
        lanes = {s: {"state": "idle", "context_tokens": None, "last_call": NOW, "subs_running": 0} for s in self.up}
        state = {}
        with mock.patch.object(theloop.halt, "last_resumed", lambda c: "2026-12-17T01:00:00+00:00"):
            theloop.resume_tells(config, rec, state, lanes, lambda s: True, lambda: False,
                                 lambda s, k: ("busy", "the owner is typing"), set(), set(), NOW)
        self.assertEqual(state.get("resume_told"), "2026-12-17T01:00:00+00:00", "the resume is not done again for all")
        self.assertEqual(state.get("resume_owed"), ["builders"])

    def test_an_idle_agent_cleared_this_pass_is_told_only_once_its_new_session_is_seen(self):
        self.run_pass(NOW)
        r = self.run_board("idle", "readers", where="readers")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.add_order()   # freed at the pass's start
        self.assertEqual(r.returncode, 0, r.stderr)
        lanes = {s: {"state": "idle", "context_tokens": None, "last_call": NOW + MIN, "subs_running": 0} for s in self.up}
        self.loop.loop_pass(self.config(), NOW + MIN, send=lambda stem, keys: self.typed.append((stem, keys)),
                            running=lambda stem: stem in self.up, lanes=lanes, seen=lambda s, t, b=None: False)
        self.assertEqual([k for s, k in self.typed if s == "readers"], ["/clear"], "nothing behind its /clear")
        self.loop.loop_pass(self.config(), NOW + 2 * MIN, send=lambda stem, keys: self.typed.append((stem, keys)),
                            running=lambda stem: stem in self.up, lanes=lanes, seen=lambda s, t, b=None: True)
        self.assertEqual(len([k for s, k in self.typed if s == "readers" and k != "/clear"]), 1)


class Settings(unittest.TestCase):
    def test_the_four_defaults_are_launcher_settings(self):
        import factory_config
        la = factory_config.DEFAULTS["launcher"]
        self.assertEqual((la["enter_pause_seconds"], la["enter_tries"], la["clear_seen_seconds"], la["unsent_minutes"]),
                         (1.0, 3, 30, 10))
        doc = open(os.path.join(KIT, "docs", "build", "factory.toml.md"), encoding="utf-8").read()
        for key in ("enter_pause_seconds", "enter_tries", "clear_seen_seconds", "unsent_minutes"):
            self.assertIn("| `%s` |" % key, doc)


class OneSender(unittest.TestCase):
    """Everything the kit types goes through typist.py: `send-keys` anywhere else in the kit fails."""

    def test_send_keys_is_in_no_file_but_the_typist(self):
        sys.path.insert(0, HERE)
        import test_v20_halt_door as D
        found = []
        for rel in D.python_files() + D.shell_files():
            if rel == "bin/typist.py":
                continue
            with open(os.path.join(KIT, rel), encoding="utf-8") as h:
                text = h.read()
            if rel.endswith(".py"):
                import ast
                tree = ast.parse(text)
                skip = D.docstrings(tree)
                hits = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                        and id(n) not in skip and re.search(r"\bsend-keys\b|\bsend\b", n.value)
                        and re.search(r"\bsend-keys\b", n.value)]
                if hits and rel != "hooks/write_fence/hook.py":   # the fence reads an agent's command: it types nothing
                    found.append(rel)
            else:
                body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
                if re.search(r"\bsend-keys\b", body):
                    found.append(rel)
        self.assertEqual(found, [], "a send-keys outside bin/typist.py: type through typist")

    def test_the_scan_finds_a_send_keys_planted_in_a_module(self):
        import ast
        tree = ast.parse("def tell(s):\n    subprocess.run(['tmux', 'send-keys', '-t', s, 'go'])\n")
        self.assertTrue(any(isinstance(n, ast.Constant) and n.value == "send-keys" for n in ast.walk(tree)))


if __name__ == "__main__":
    unittest.main()
