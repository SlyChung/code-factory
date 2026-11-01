#!/usr/bin/env python3
"""Tests for the run console (v13, bin/fleetconsole.py): `factory runs` on a terminal.

The console is a pure state machine with a thin curses layer over it. These tests drive the state machine without a
terminal: the queue's entries (as fleetruns.entries gives them) and a key in, the next state and an action out.

    python3 -m unittest discover -s bin/tests -p 'test_fleetconsole.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)

OWNER = "kit"


def entry(rid, user=OWNER, sudo=False, problem=None, fp="f1", task="clock-t2", sender="builders",
          purpose="list the builders' folder", lines=None):
    return {"id": rid, "path": "/q/%s.md" % rid, "problem": problem, "fingerprint": fp, "task": None if problem else task,
            "from": None if problem else sender, "user": None if problem else user, "sudo": sudo,
            "purpose": None if problem else purpose,
            "lines": lines if lines is not None else ["run request %s, fingerprint %s" % (rid, fp), "", "the file", ""]}


A = "2026-10-29-builders-clock-t2-a-first"
B = "2026-10-29-builders-clock-t2-b-second"
C = "2026-10-29-builders-clock-t2-c-third"


class Machine(unittest.TestCase):
    def setUp(self):
        import fleetconsole
        self.fc = fleetconsole
        self.st = fleetconsole.State(owner=OWNER)

    def load(self, *entries, handled=()):
        self.fc.update(self.st, list(entries), list(handled))

    def keys(self, *keys):
        actions = [self.fc.press(self.st, k) for k in keys]
        return [a for a in actions if a is not None]


class TheList(Machine):
    def test_arrows_and_j_k_move_within_the_list(self):
        self.load(entry(A), entry(B), entry(C))
        self.assertEqual(self.st.selected, A)
        self.keys("down")
        self.assertEqual(self.st.selected, B)
        self.keys("j", "j", "j")
        self.assertEqual(self.st.selected, C, "it stops at the last row")
        self.keys("up", "k", "k")
        self.assertEqual(self.st.selected, A, "and at the first")

    def test_a_number_jumps_to_its_row(self):
        self.load(entry(A), entry(B), entry(C))
        self.keys("3")
        self.assertEqual(self.st.selected, C)
        self.keys("9")
        self.assertEqual(self.st.selected, C, "a row that isn't there changes nothing")
        self.keys("1")
        self.assertEqual(self.st.selected, A)

    def test_the_selection_follows_its_id_across_a_redraw(self):
        self.load(entry(B), entry(C))
        self.keys("down")
        self.assertEqual(self.st.selected, C)
        self.load(entry(A), entry(B), entry(C))           # a request filed before it: the rows renumber
        self.assertEqual(self.st.selected, C)
        self.load(entry(A), entry(B))                     # it was run or denied elsewhere: the nearest row
        self.assertEqual(self.st.selected, B)

    def test_a_new_request_is_marked_new_and_rings_once(self):
        self.load(entry(A))
        self.assertEqual((self.st.new, self.st.bell), (set(), False), "the queue at start is not new")
        self.load(entry(A), entry(B))
        self.assertEqual((self.st.new, self.st.bell), ({B}, True))
        self.load(entry(A), entry(B))
        self.assertEqual((self.st.new, self.st.bell), ({B}, False), "the bell rings once for it")
        self.keys("down")
        self.assertEqual(self.st.new, set(), "selecting it clears the mark")

    def test_q_and_esc_quit(self):
        self.load(entry(A))
        self.assertEqual(self.keys("q"), [("quit",)])
        st = self.fc.State(owner=OWNER)
        self.fc.update(st, [entry(A)], [])
        self.assertEqual(self.fc.press(st, "esc"), ("quit",))

    def test_h_toggles_the_last_verdicts(self):
        handled = [{"id": "2026-10-28-builders-clock-t1-x", "verdict": "ran, exit 0"}]
        self.load(entry(A), handled=handled)
        self.assertFalse(self.st.show_handled)
        self.keys("h")
        self.assertTrue(self.st.show_handled)
        self.assertTrue(any("ran, exit 0" in text for text, _ in self.fc.render(self.st, 100, 30)))
        self.keys("h")
        self.assertFalse(self.st.show_handled)

    def test_an_empty_queue_has_nothing_to_open(self):
        self.load()
        self.assertEqual(self.keys("enter", "d", "down"), [])
        self.assertEqual(self.st.mode, "list")


class ThePreview(Machine):
    def test_enter_opens_it_with_the_focus_on_back(self):
        self.load(entry(A))
        self.keys("enter")
        self.assertEqual(self.st.mode, "preview")
        self.assertEqual(self.fc.buttons(self.st), ["Back", "Run", "Deny"])
        self.assertEqual(self.st.focus, 0)
        self.assertEqual(self.st.preview["fingerprint"], "f1", "the fingerprint is taken when it opens")

    def test_a_stray_second_enter_runs_nothing(self):
        self.load(entry(A))
        self.assertEqual(self.keys("enter", "enter"), [])
        self.assertEqual(self.st.mode, "list")

    def test_right_then_enter_runs_what_was_shown(self):
        self.load(entry(A, fp="f1"))
        self.assertEqual(self.keys("enter", "right", "enter"), [("run", A, "f1")])
        self.assertEqual(self.st.mode, "list")

    def test_left_and_right_stay_on_the_buttons(self):
        self.load(entry(A))
        self.keys("enter", "left")
        self.assertEqual(self.st.focus, 0)
        self.keys("right", "right", "right")
        self.assertEqual(self.st.focus, 2)

    def test_root_another_user_and_sudo_ask_once_more(self):
        for e, label in ((entry(A, user="root"), "Run as root"), (entry(A, user="builder2"), "Run as builder2"),
                         (entry(A, sudo=True), "Run, with sudo")):
            with self.subTest(label=label):
                self.st = self.fc.State(owner=OWNER)
                self.load(e)
                self.assertEqual(self.keys("enter", "right", "enter"), [], "Run asks again")
                self.assertEqual((self.st.mode, self.fc.buttons(self.st), self.st.focus), ("confirm", ["Back", label], 0))
                self.assertEqual(self.keys("enter"), [], "the focus is on Back again")
                self.assertEqual(self.st.mode, "preview")
                self.assertEqual(self.keys("right", "enter", "right", "enter"), [("run", A, "f1")])

    def test_an_invalid_request_can_only_be_denied(self):
        self.load(entry(A, problem="missing purpose"))
        self.keys("enter")
        self.assertEqual(self.fc.buttons(self.st), ["Back", "Deny"])
        self.keys("right", "enter")
        self.assertEqual(self.st.mode, "reason")

    def test_a_file_that_changes_while_open_offers_only_back(self):
        self.load(entry(A, fp="f1"))
        self.keys("enter")
        self.load(entry(A, fp="f2"))
        self.assertTrue(self.st.preview["changed"])
        self.assertEqual(self.fc.buttons(self.st), ["Back"])
        self.assertTrue(any("changed" in text for text, _ in self.fc.render(self.st, 100, 30)))
        self.assertEqual(self.keys("right", "enter"), [])
        self.assertEqual(self.st.mode, "list")
        self.assertEqual(self.keys("enter", "right", "enter"), [("run", A, "f2")], "reopening shows the new content")

    def test_a_file_that_goes_while_open_offers_only_back(self):
        self.load(entry(A), entry(B))
        self.keys("enter")
        self.load(entry(B))
        self.assertEqual(self.fc.buttons(self.st), ["Back"])

    def test_long_requests_scroll(self):
        self.load(entry(A, lines=["line %d" % i for i in range(100)]))
        self.keys("enter")
        self.st.page = 10
        self.keys("down", "down")
        self.assertEqual(self.st.preview["scroll"], 2)
        self.keys("pgdn")
        self.assertEqual(self.st.preview["scroll"], 12)
        self.keys("pgup", "pgup")
        self.assertEqual(self.st.preview["scroll"], 0)
        self.keys(*["pgdn"] * 20)
        self.assertEqual(self.st.preview["scroll"], 90, "it stops at the last page")


class TheReason(Machine):
    def test_deny_asks_for_a_reason_that_is_not_empty(self):
        self.load(entry(A))
        self.keys("enter", "right", "right", "enter")
        self.assertEqual(self.st.mode, "reason")
        self.assertEqual(self.keys("enter"), [], "an empty reason is refused")
        self.assertEqual(self.keys(" ", "enter"), [], "and one of spaces")
        self.assertIn("reason", self.st.message)
        self.assertEqual(self.keys("backspace", *"not here", "enter"), [("deny", A, "not here")])
        self.assertEqual(self.st.mode, "list")

    def test_d_on_the_list_denies_the_selected_one(self):
        self.load(entry(A), entry(B))
        self.keys("down", "d")
        self.assertEqual(self.st.mode, "reason")
        self.assertEqual(self.keys(*"no", "enter"), [("deny", B, "no")])

    def test_esc_cancels(self):
        self.load(entry(A))
        self.keys("d", *"half a reason", "esc")
        self.assertEqual(self.st.mode, "list")
        self.assertEqual(self.st.reason, "")


class TheScreen(Machine):
    def test_a_row_shows_its_number_task_sender_root_or_sudo_and_purpose_cut_to_the_width(self):
        self.load(entry(A, user="root", purpose="x" * 300), entry(B, sudo=True), entry(C, problem="missing purpose"))
        lines = [text for text, _ in self.fc.render(self.st, 80, 30)]
        rows = [l for l in lines if "clock-t2" in l or "invalid" in l]
        self.assertTrue(rows[0].lstrip().startswith("1") and "ROOT" in rows[0] and "builders" in rows[0], rows)
        self.assertIn("sudo", rows[1])
        self.assertIn("invalid: missing purpose", rows[2])
        self.assertTrue(all(len(l) <= 80 for l in lines), "nothing runs past the screen")

    def test_the_footer_names_the_keys_and_the_last_result(self):
        self.load(entry(A))
        self.st.message = "ran %s, exit 0" % A
        lines = [text for text, _ in self.fc.render(self.st, 120, 30)]
        self.assertIn("ran %s, exit 0" % A, "\n".join(lines))
        self.assertTrue(any("Enter" in l and "q" in l for l in lines[-3:]), lines[-3:])

    def test_the_selected_row_and_the_focused_button_are_marked(self):
        self.load(entry(A), entry(B))
        self.keys("down")
        marked = [text for text, attr in self.fc.render(self.st, 100, 30) if attr == "selected"]
        self.assertEqual(len(marked), 1)
        self.assertTrue(marked[0].split()[0] == "2", marked)
        self.keys("enter")
        focused = [text for text, attr in self.fc.render(self.st, 100, 30) if attr == "buttons"]
        self.assertEqual(len(focused), 1)
        self.assertIn("[ Back ]", focused[0])


# ---------------------------------------------------------------- the real console, under a pty

import fcntl      # noqa: E402
import glob       # noqa: E402
import pty        # noqa: E402
import select     # noqa: E402
import struct     # noqa: E402
import termios    # noqa: E402
import time       # noqa: E402

sys.path.insert(0, HERE)
from test_fleetruns import Console, request  # noqa: E402  (Console has no tests of its own)

DOWN, RIGHT, ENTER = "\x1bOB", "\x1bOC", "\r"        # xterm's terminfo keys (kcud1, kcuf1), as a terminal sends them


class UnderAPty(Console):
    """`factory runs` on a terminal opens the console: the real one, driven through a pty as the owner would."""

    def setUp(self):
        super().setUp()
        self.count = os.path.join(self.tmp, "ran.txt")
        block = "echo hello from the run\necho ran >> %s\n" % self.count
        self.first, _ = self.file(request(cwd=self.P("builders"), user=self.user, block=block), slug="a-first")
        self.second, _ = self.file(request(cwd=self.P("builders"), user=self.user, block=block), slug="b-second")

    def spawn(self):
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(self.root)
                env = dict(self.env(), TERM="xterm", ESCDELAY="25", LINES="", COLUMNS="")
                env = {k: v for k, v in env.items() if v != ""}
                os.execve(os.path.join(BIN, "factory"), [os.path.join(BIN, "factory"), "runs"], env)
            finally:
                os._exit(127)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
        self.addCleanup(self.reap, pid, fd)
        self.pid, self.fd, self.seen = pid, fd, ""
        return pid, fd

    def reap(self, pid, fd):
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        try:
            os.waitpid(pid, 0)
        except ChildProcessError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass

    def until(self, text, timeout=30):
        """Read the screen until text has appeared since the last call. -> what was read."""
        deadline, got = time.time() + timeout, ""
        while text not in got:
            left = deadline - time.time()
            self.assertGreater(left, 0, "%r never appeared; the screen showed: %r" % (text, (self.seen + got)[-2000:]))
            ready, _, _ = select.select([self.fd], [], [], min(left, 0.5))
            if ready:
                try:
                    chunk = os.read(self.fd, 65536).decode("utf-8", "replace")
                except OSError:
                    break
                if not chunk:
                    break
                got += chunk
        self.seen += got
        self.assertIn(text, got)
        return got

    def send(self, keys):
        os.write(self.fd, keys.encode())

    def finish(self):
        self.send("q")
        deadline = time.time() + 30
        while time.time() < deadline:
            done, status = os.waitpid(self.pid, os.WNOHANG)
            if done:
                return os.waitstatus_to_exitcode(status)
            try:
                select.select([self.fd], [], [], 0.2)
                os.read(self.fd, 65536)
            except OSError:
                pass
        self.fail("the console did not quit on q")

    def ran(self):
        try:
            with open(self.count) as h:
                return len(h.read().splitlines())
        except FileNotFoundError:
            return 0

    def test_down_enter_right_enter_runs_the_second_request_once(self):
        self.spawn()
        self.until("RUN REQUESTS WAITING")
        self.send(DOWN)
        time.sleep(0.3)
        self.send(ENTER)
        self.until("fingerprint")
        self.send(RIGHT)
        time.sleep(0.3)
        self.send(ENTER)
        self.until("exit 0; log")
        self.until("Press Enter")
        self.send(ENTER)
        self.until("RUN REQUESTS WAITING")
        self.assertEqual(self.finish(), 0)
        self.assertEqual(self.ran(), 1, "the block ran once")
        self.assertEqual(len(glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % self.second))), 1)
        self.assertEqual(glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % self.first)), [])
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % self.second)))
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/%s.md" % self.first)), "the other one waits")
        self.assertEqual(len(self.mailbox("builders")), 1, "the result letter")
        logged = "".join(open(p).read() for p in glob.glob(self.P("data/primary/fleet-ops/*.log")))
        self.assertIn("\tfactory run\t[\"%s\"]\t" % self.second, logged, "the run log names the run, as factory run does")

    def run_shown(self, rid, shown_print):
        import subprocess
        code = ("import sys; sys.path[:0] = %r\nimport fleetlib, fleetconsole, fleetruns\n"
                "config = fleetlib.config()\n"
                "e = next((e for e in fleetruns.entries(config) if e['id'] == %r), None)\n"
                "try:\n    print('exit', fleetconsole.run_shown(config, e, %r))\n"
                "except fleetlib.Refused as r:\n    print('refused:', r)\n" % ([BIN, os.path.join(os.path.dirname(BIN), "hooks")],
                                                                              rid, shown_print))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=self.env(), cwd=self.root,
                           timeout=60)
        return r.stdout + r.stderr

    def test_what_runs_is_what_was_shown(self):
        import fleetruns
        path = self.P("correspondence/runs/%s.md" % self.second)
        with open(path, "rb") as h:
            shown_print = fleetruns.fingerprint(h.read())
        with open(path, "a") as h:
            h.write("\n")                                 # the file changes after the preview opened
        out = self.run_shown(self.second, shown_print)
        self.assertIn("refused:", out)
        self.assertIn("changed since it was shown", out)
        self.assertEqual(self.ran(), 0)
        self.assertIn("refused:", self.run_shown("2026-10-29-builders-clock-t2-gone", shown_print), "a request gone")

    def test_ctrl_c_on_the_list_closes_it_cleanly(self):
        self.spawn()
        self.until("RUN REQUESTS WAITING")
        self.send("\x03")
        got = self.until("the console closed")
        self.assertNotIn("Traceback", got)
        self.assertEqual(self.ran(), 0)

    def test_the_usage_and_the_readme_name_the_console(self):
        import subprocess
        r = subprocess.run([os.path.join(BIN, "factory"), "help"], capture_output=True, text=True, env=self.env())
        self.assertIn("runs [--list]", r.stdout)
        self.assertIn("the console", r.stdout)
        readme = open(os.path.join(BIN, "README.md")).read()
        for needle in ("| `runs` |", "| `runs --list` |", "| Up/Down or `j`/`k` |", "| `d` |", "| `h` |",
                       "any part of an id"):
            with self.subTest(needle=needle):
                self.assertIn(needle, readme)

    def test_enter_twice_runs_nothing(self):
        self.spawn()
        self.until("RUN REQUESTS WAITING")
        self.send(ENTER)
        self.until("fingerprint")
        self.send(ENTER)
        self.until("RUN REQUESTS WAITING")
        self.assertEqual(self.finish(), 0)
        self.assertEqual(self.ran(), 0)
        self.assertEqual(glob.glob(self.P("data/primary/fleet-ops/runs/*.log")), [])
        for rid in (self.first, self.second):
            self.assertTrue(os.path.isfile(self.P("correspondence/runs/%s.md" % rid)))
        self.assertEqual(self.mailbox("builders"), [])


if __name__ == "__main__":
    unittest.main()
