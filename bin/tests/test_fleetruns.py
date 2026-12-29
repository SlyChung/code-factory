#!/usr/bin/env python3
"""Tests for the run console: `factory runs`, `factory run <id>` and `factory deny <id> "<reason>"` (V6, CO-09).

Each test builds a throwaway factory with its own factory.toml ($FACTORY_TOML), a fake `tmux` and a fake `sudo` first on
PATH (both log their calls; the fake sudo runs the command as the test's own user), and runs `factory` as the owner would,
with CLAUDECODE cleared. Requests run for real, as the test's user, in the test's folders. Nothing live is touched.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns.py'
"""
import getpass
import glob
import json
import os
import stat
import select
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
ORDER = 7
WO = "wo%d" % ORDER  # built, so no work-order number is written out in the kit

FAKE_TMUX = """#!/bin/sh
echo "tmux $*" >> "$FAKE_CALLS"
case "$1" in
  list-sessions) [ -f "$FAKE_SESSIONS" ] && cat "$FAKE_SESSIONS" || exit 1 ;;
  capture-pane) printf '%s\\n' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' '\u276f ' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' ;;   # v20.3 (K1): an empty input box
esac
"""

FAKE_SUDO = """#!/bin/sh
echo "sudo $*" >> "{calls}"
[ "$1" = "-u" ] && shift 2
[ "$1" = "--" ] && shift
exec "$@"
"""

CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[agents.builders]
type = "trade"
dir = "builders"

[agents.readers]
type = "trade"
dir = "readers"
"""

BLOCK = "echo hello from the run\nls\n"


def request(task="p1-t2-builders", wo=ORDER, sender="builders", purpose="list the builders' folder, for the test", cwd=None,
            user=None, changes="nothing", undo="none", block=BLOCK, extra="", fence="```sh", batch="fix"):
    lines = ["---", "task: %s" % task, "wo: %s" % wo, "from: %s" % sender, "purpose: %s" % purpose, "cwd: %s" % cwd,
             "user: %s" % user, "changes: %s" % changes, "undo: %s" % undo] + (["batch: %s" % batch] if batch else [])
    return "\n".join(lines) + "\n" + extra + "---\n\n" + fence + "\n" + block + "```\n"


class Console(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-runs-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        self.fakes = os.path.join(self.tmp, "fakes")
        self.calls = os.path.join(self.tmp, "calls.txt")
        self.sessions = os.path.join(self.tmp, "sessions.txt")
        self.toml = os.path.join(self.root, "factory", "factory.toml")
        os.makedirs(os.path.dirname(self.toml))
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root))
        os.makedirs(self.fakes)
        # the fake sudo logs to a path written into it: the run's environment is bare, so it cannot carry one
        for name, text in (("tmux", FAKE_TMUX), ("sudo", FAKE_SUDO.replace("{calls}", self.calls))):
            path = os.path.join(self.fakes, name)
            with open(path, "w") as h:
                h.write(text)
            os.chmod(path, 0o755)
        os.makedirs(self.P("builders"))
        open(self.P("builders/marker.txt"), "w").close()
        code, out = self.factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.user = getpass.getuser()

    def P(self, rel):
        return os.path.join(self.root, rel)

    def env(self):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(FAKE_CALLS=self.calls, FAKE_SESSIONS=self.sessions, FACTORY_TOML=self.toml, HOME=self.tmp,
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        return env

    def factory(self, *args, answers=None):
        r = subprocess.run([os.path.join(BIN, "factory")] + list(args), capture_output=True, text=True, env=self.env(),
                           cwd=self.root, input=answers, timeout=60, stdin=None if answers is not None else subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def file(self, text, name=None, sender="builders", task="p1-t2-builders", wo=True, slug="list-the-folder"):
        name = name or "2026-10-29-%s-%s-%s.md" % (sender, WO if wo else re.sub(r"^p[0-9a-z]+-(t[0-9]+)-.*", r"\1", task), slug)
        path = self.P("correspondence/runs/" + name)
        with open(path, "w") as h:
            h.write(text)
        return name[:-3], path

    def calls_text(self):
        try:
            with open(self.calls) as h:
                return h.read()
        except FileNotFoundError:
            return ""

    def mailbox(self, stem):
        box = self.P("correspondence/" + stem)
        return sorted(n for n in os.listdir(box) if n.endswith(".md"))


class TheQueue(Console):
    def test_init_makes_the_queue(self):
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/handled")))

    def test_runs_lists_task_sender_purpose_and_root(self):
        mine, _ = self.file(request(cwd=self.P("builders"), user=self.user))
        root, _ = self.file(request(cwd="/", user="root", purpose="install a package"), slug="install-it")
        bad, _ = self.file("not a request\n", slug="broken")
        code, out = self.factory("runs")
        self.assertEqual(code, 0, out)
        lines = {line.split()[0]: line for line in out.splitlines() if line.startswith("2026-")}
        self.assertEqual(sorted(lines), sorted([mine, root, bad]))
        self.assertIn("p1-t2-builders", lines[mine])
        self.assertIn("builders", lines[mine])
        self.assertIn("list the builders' folder", lines[mine])
        self.assertIn("ROOT", lines[root])
        self.assertNotIn("ROOT", lines[mine])
        self.assertIn("invalid", lines[bad])

    def test_an_empty_queue(self):
        code, out = self.factory("runs")
        self.assertEqual((code, "no run requests" in out), (0, True), out)


class Refusals(Console):
    def refused(self, text, why, **kw):
        rid, path = self.file(text, **kw)
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn(why, out)
        self.assertTrue(os.path.isfile(path), "a refused request stays in the queue")
        self.assertNotIn("hello from the run", out)
        return out

    def test_a_missing_or_doubled_field(self):
        good = request(cwd=self.P("builders"), user=self.user)
        for field in ("task", "wo", "from", "purpose", "cwd", "user", "changes", "undo"):
            with self.subTest(missing=field):
                text = "\n".join(l for l in good.splitlines() if not l.startswith(field + ":")) + "\n"
                self.refused(text, "missing %s" % field)
        self.refused(request(cwd=self.P("builders"), user=self.user, extra="cwd: /tmp\n"), "more than one cwd")
        self.refused(request(cwd=self.P("builders"), user=self.user, extra="user: root\n"), "more than one user")
        self.refused(request(cwd=self.P("builders"), user="root, %s" % self.user), "one user")
        self.refused(request(cwd=self.P("builders") + ", /tmp", user=self.user), "one absolute cwd")
        self.refused(request(cwd="builders", user=self.user), "one absolute cwd")
        self.refused(request(cwd=self.P("builders"), user=self.user, extra="shell: zsh\n"), "unknown field shell")

    def test_the_block_is_the_whole_request(self):
        good = request(cwd=self.P("builders"), user=self.user)
        self.refused(good + "\nand also run this\n", "one command block and nothing else")
        self.refused(good + "\n```sh\nls\n```\n", "one command block and nothing else")
        self.refused(good.replace("```sh\n" + BLOCK + "```\n", ""), "one command block and nothing else")
        self.refused(request(cwd=self.P("builders"), user=self.user, block=""), "the command block is empty")

    def test_the_name_and_the_fields_agree(self):
        self.refused(request(cwd=self.P("builders"), user=self.user, sender="readers"), "from: readers", sender="builders")
        self.refused(request(cwd=self.P("builders"), user=self.user, task="p1-t3-builders", wo="none"), "task: p1-t3-builders", wo=False)
        self.refused(request(cwd=self.P("builders"), user=self.user, wo=8), "wo: 8")
        self.refused(request(cwd=self.P("builders"), user=self.user, wo="none"), "wo: none", wo=True)
        self.refused(request(cwd=self.P("builders"), user=self.user, task="Clock T2"), "is no task's name")

    def test_who_may_file_one(self):
        self.refused(request(cwd=self.P("builders"), user=self.user, sender="orchestrator"), "trades, the inspector and the millwright",
                     sender="orchestrator")
        self.refused(request(cwd=self.P("builders"), user=self.user, sender="ghost"), "trades, the inspector and the millwright",
                     sender="ghost")

    def test_output_and_notify(self):
        # the v10 review: output is a file name in the console's own results folder, never a path
        good = dict(cwd=self.P("builders"), user=self.user)
        for value in ("/etc/results.txt", self.P("builders/results.txt"), "../x", "a/b", ".hidden", "x y"):
            with self.subTest(output=value):
                self.refused(request(extra="output: %s\n" % value, **good), "a file name")
        os.makedirs(self.P("correspondence/runs/results"), exist_ok=True)
        open(self.P("correspondence/runs/results/taken.txt"), "w").close()
        self.refused(request(extra="output: taken.txt\n", **good), "already exists")
        self.refused(request(extra="notify: ghost\n", **good), "notify: ghost")

    def test_a_nul_anywhere_is_refused(self):
        self.refused(request(cwd=self.P("builders"), user=self.user, block="echo a\x00b\n"), "NUL")

    def test_refusals_and_the_list_print_no_raw_control_characters(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, purpose="tidy \x1b]52;c;cHduZWQ=\x07 up"))
        code, out = self.factory("runs")
        self.assertEqual(code, 0, out)
        self.assertNotIn("\x1b", out)
        self.assertIn("<U+001B", out)
        bad, _ = self.file(request(cwd=self.P("builders") + "\x1b[2J", user=self.user), slug="odd-cwd")
        code, out = self.factory("run", bad, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertNotIn("\x1b", out)
        code, out = self.factory("deny", rid, "no \x1b[31m thanks")
        self.assertEqual(code, 0, out)
        self.assertNotIn("\x1b", out)
        with open(self.P("correspondence/builders/" + self.mailbox("builders")[0])) as h:
            self.assertNotIn("\x1b", h.read())

    def test_an_unknown_or_odd_id(self):
        for rid in ("2026-10-29-builders-nothing", "../factory/factory", "x/y"):
            with self.subTest(rid=rid):
                code, out = self.factory("run", rid, answers="y\n")
                self.assertEqual(code, 2, out)

    def test_inside_an_agent_session(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user))
        env = dict(self.env(), CLAUDECODE="1")
        r = subprocess.run([os.path.join(BIN, "factory"), "run", rid], capture_output=True, text=True, env=env, input="y\n",
                           cwd=self.root, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertNotIn("hello from the run", r.stdout)


class Running(Console):
    def test_shown_verbatim_asked_run_logged_mailed_and_moved(self):
        rid, path = self.file(request(cwd=self.P("builders"), user=self.user))
        with open(path) as h:
            text = h.read()
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn(text.strip(), out, "the request is shown exactly as filed")
        self.assertIn("fingerprint", out)
        self.assertIn("Run it? [y/N]", out)
        self.assertIn("hello from the run", out)
        self.assertIn("marker.txt", out, "it ran in the request's cwd")
        self.assertIn("exit 0", out)
        # the log holds the output; the request moved, unchanged, with its verdict beside it
        logs = glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid))
        self.assertEqual(len(logs), 1, logs)
        log = logs[0]
        with open(log) as h:
            logged = h.read()
        # the v10 review: the log holds output, so only the owner reads it
        self.assertEqual(stat.S_IMODE(os.stat(log).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(log)).st_mode), 0o700)
        self.assertIn("hello from the run", logged)
        self.assertIn("exit 0", logged)
        self.assertFalse(os.path.exists(path))
        with open(self.P("correspondence/runs/handled/%s.md" % rid)) as h:
            self.assertEqual(h.read(), text)
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            verdict = h.read()
        self.assertIn("ran, exit 0", verdict)
        # the sender's letter carries the verdict and the log's path, never the output
        letters = self.mailbox("builders")
        self.assertEqual(len(letters), 1, letters)
        self.assertTrue(letters[0].startswith("20") and ("-owner-%s-" % WO) in letters[0], letters)
        with open(self.P("correspondence/builders/" + letters[0])) as h:
            letter = h.read()
        self.assertIn("**Task:** p1-t2-builders", letter)
        self.assertIn("exit 0", letter)
        self.assertIn(log, letter)
        self.assertNotIn("hello from the run", letter)
        self.assertIn("poke owed to builders", out)

    def test_a_running_sender_is_poked_with_the_path_only(self):
        with open(self.sessions, "w") as h:
            h.write("toyworks-builders\n")
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, purpose="echo; rm -rf ~ $(touch x)"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        letter = self.P("correspondence/builders/" + self.mailbox("builders")[0])
        self.assertIn("send-keys -t toyworks-builders: -l New mail: %s\n" % letter, self.calls_text())
        self.assertNotIn("rm -rf", self.calls_text())

    def test_no_or_no_answer_runs_nothing(self):
        rid, path = self.file(request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("run", rid, answers="n\n")
        self.assertEqual(code, 2, out)
        self.assertNotIn("hello from the run", out.split("Run it?")[1], "the block is shown, not run")
        self.assertTrue(os.path.isfile(path))
        code, out = self.factory("run", rid)
        self.assertEqual(code, 2, out)
        self.assertNotIn("hello from the run", out.split("Run it?")[1])
        self.assertEqual(self.mailbox("builders"), [])
        self.assertEqual(glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid)), [])

    def test_a_failing_command_is_reported_with_its_exit_code(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, block="echo first\nfalse\necho never\n"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("exit 1", out)
        self.assertNotIn("never", out.split("Run it?")[1], "it stops at the first failing line")
        with open(self.P("correspondence/builders/" + self.mailbox("builders")[0])) as h:
            self.assertIn("exit 1", h.read())

    def test_root_and_another_user_go_through_sudo(self):
        for user in ("root", "builder2"):
            with self.subTest(user=user):
                rid, _ = self.file(request(cwd=self.P("builders"), user=user), slug="as-" + user)
                code, out = self.factory("run", rid, answers="y\n")
                self.assertEqual(code, 0, out)
                self.assertRegex(self.calls_text(), r"sudo -u %s -- /\S*/bash --noprofile --norc -e -c" % user)
                self.assertIn("hello from the run", out)

    def test_the_owner_s_own_user_runs_without_sudo(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(self.factory("run", rid, answers="y\n")[0], 0)
        self.assertNotIn("sudo", self.calls_text())

    def test_a_fifo_where_a_request_should_be_is_refused_not_waited_on(self):
        # review of #2, item 4: parse opened with a plain open(), which blocks on a FIFO
        os.makedirs(self.P("correspondence/runs"), exist_ok=True)
        path = self.P("correspondence/runs/2026-10-29-builders-t2-blocker.md")
        os.mkfifo(path)
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport fleetruns\n"
                            "class C: pass\n"
                            "try:\n    fleetruns.parse(C(), %r)\nexcept fleetruns.Invalid as e:\n    print('Invalid', e)\n"
                            % ([BIN, os.path.join(KIT, "hooks")], path)], capture_output=True, text=True, timeout=20)
        self.assertIn("Invalid", r.stdout, r.stderr)
        self.assertIn("not a regular file", r.stdout)

    def test_a_request_larger_than_64_kib_is_refused_unread(self):
        # the review of #2: read_request read a regular file to the end with no cap
        os.makedirs(self.P("correspondence/runs"), exist_ok=True)
        path = self.P("correspondence/runs/2026-10-29-builders-t2-huge.md")
        with open(path, "w") as h:
            h.write("x" * (64 * 1024 + 1))
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport fleetruns\n"
                            "try:\n    fleetruns.read_request(%r)\nexcept fleetruns.Invalid as e:\n    print('Invalid', e)\n"
                            % ([BIN, os.path.join(KIT, "hooks")], path)], capture_output=True, text=True, timeout=20)
        self.assertIn("Invalid", r.stdout, r.stderr)
        self.assertIn("larger than 64 KiB", r.stdout)

    def test_odd_characters_are_made_visible(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user,
                                   block="echo safe​‮; ls\x1b[2J\n", purpose="tidy up"))
        code, out = self.factory("run", rid, answers="n\n")
        for shown in ("<U+200B ZERO WIDTH SPACE>", "<U+202E RIGHT-TO-LEFT OVERRIDE>", "<U+001B", "<U+00A0 NO-BREAK SPACE>"):
            with self.subTest(shown=shown):
                self.assertIn(shown, out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("‮", out)
        self.assertIn("4 characters that are not plain printable ASCII", out)

    def test_a_request_changed_after_it_was_shown_is_refused(self):
        rid, path = self.file(request(cwd=self.P("builders"), user=self.user))
        p = subprocess.Popen([os.path.join(BIN, "factory"), "run", rid], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=self.env(), cwd=self.root)
        seen, deadline = b"", time.time() + 30
        while b"Run it?" not in seen and time.time() < deadline:
            ready, _, _ = select.select([p.stdout], [], [], 1)
            if ready:
                chunk = os.read(p.stdout.fileno(), 4096)
                if not chunk:
                    break
                seen += chunk
        self.assertIn(b"Run it?", seen)
        with open(path, "a") as h:
            h.write("\n")
        rest, _ = p.communicate(b"y\n", timeout=30)
        out = (seen + rest).decode()
        self.assertEqual(p.returncode, 2, out)
        self.assertIn("changed since it was shown", out)
        self.assertNotIn("hello from the run", out.split("Run it?")[1])
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid)), [])

    def test_output_and_notify(self):
        results = self.P("correspondence/runs/results/p1-t2-builders-results.txt")
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, sender="builders",
                                   extra="output: p1-t2-builders-results.txt\nnotify: readers\n"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        with open(results) as h:
            self.assertIn("hello from the run", h.read())
        self.assertEqual(stat.S_IMODE(os.stat(results).st_mode), 0o600)
        self.assertEqual(len(self.mailbox("builders")), 1)
        self.assertEqual(len(self.mailbox("readers")), 1, "notify gets the letter too")
        with open(self.P("correspondence/readers/" + self.mailbox("readers")[0])) as h:
            self.assertIn(results, h.read())

    def test_output_never_follows_a_link(self):
        # the review swapped a folder for a link mid-run; the console opens its results folder and the file without
        # following either, so a planted link fails the write instead of landing outside
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        os.makedirs(self.P("correspondence/runs"), exist_ok=True)
        os.symlink(outside, self.P("correspondence/runs/results"))
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, extra="output: out.txt\n"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertNotEqual(code, 0, out)
        self.assertEqual(os.listdir(outside), [])

    def test_the_run_gets_a_bare_environment_and_no_terminal(self):
        marker = os.path.join(self.tmp, "bash_env.sh")
        with open(marker, "w") as h:
            h.write("echo SOURCED-BASH-ENV\n")
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user,
                                   block="env | sort\nread line\necho got-a-line\n"))
        env = dict(self.env(), BASH_ENV=marker, MARK_FROM_THE_OWNER="leaked")
        r = subprocess.run([os.path.join(BIN, "factory"), "run", rid], capture_output=True, text=True, env=env,
                           input="y\nsomething typed\n", cwd=self.root, timeout=60)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        ran = out.split("Run it?")[1]
        self.assertNotIn("SOURCED-BASH-ENV", ran)
        self.assertNotIn("MARK_FROM_THE_OWNER", ran)
        self.assertNotIn("got-a-line", ran, "stdin is /dev/null, not the owner's terminal")
        self.assertIn("exit 1", ran)

    def test_sudo_in_the_block_is_flagged_and_its_cached_login_dropped(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, block="sudo true\n"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertIn("runs sudo itself", out.split("Run it?")[0])
        self.assertIn("sudo -k", self.calls_text())

    def test_the_result_letter_s_date_carries_the_time_with_its_zone(self):
        # v16.8 (K7): `**Date:** 2026-11-12 22:25 -05:00`; the name keeps the date alone, the same day
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        [name] = self.mailbox("builders")
        with open(self.P("correspondence/builders/" + name)) as h:
            date = [l for l in h.read().splitlines() if l.startswith("**Date:**")]
        found = re.fullmatch(r"\*\*Date:\*\* (\d{4}-\d\d-\d\d) \d\d:\d\d [+-]\d\d:\d\d", date[0])
        self.assertIsNotNone(found, date)
        self.assertTrue(name.startswith(found.group(1) + "-"), name)

    def test_two_result_letters_of_one_name_both_arrive(self):
        for sender, slug in (("builders", "same-slug"), ("readers", "same-slug")):
            rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, sender=sender, extra="notify: readers\n"),
                               sender=sender, slug=slug)
            code, out = self.factory("run", rid, answers="y\n")
            self.assertEqual(code, 0, out)
        self.assertEqual(len(self.mailbox("readers")), 2, self.mailbox("readers"))

    def test_an_interrupted_run_can_run_again(self):
        # the sleep first: the re-review of #2 found the kill could land before Popen returned, a race under load
        rid, path = self.file(request(cwd=self.P("builders"), user=self.user,
                                      block="sleep 0.2\nkill -INT $PPID\nsleep 5\n"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertNotEqual(code, 0, out)
        self.assertIn("interrupted", out)
        self.assertTrue(os.path.isfile(path), "the request stays in the queue")
        with open(path, "w") as h:
            h.write(request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid))), 2)

    def test_an_interrupt_while_the_block_is_starting_is_refused_cleanly(self):
        # the re-review of #2: Popen sat outside the try, so a Ctrl-C while it started died with a traceback and the
        # log never said so. The wrapper raises the interrupt at Popen for the block, every time.
        rid, path = self.file(request(cwd=self.P("builders"), user=self.user))
        wrapper = os.path.join(self.tmp, "interrupt_at_popen.py")
        with open(wrapper, "w") as h:
            h.write("import subprocess, sys\nsys.path.insert(0, %r)\nimport factorycli\nreal = subprocess.Popen\n"
                    "def popen(command, *args, **kwargs):\n"
                    "    if '--noprofile' in command:\n        raise KeyboardInterrupt\n"
                    "    return real(command, *args, **kwargs)\n"
                    "subprocess.Popen = popen\nsys.exit(factorycli.main(sys.argv[1:]))\n" % BIN)
        r = subprocess.run([sys.executable, wrapper, "run", rid], capture_output=True, text=True, env=self.env(),
                           cwd=self.root, input="y\n", timeout=60)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertIn("interrupted: the request stays in the queue", out)
        self.assertTrue(os.path.isfile(path), "the request stays in the queue")
        logs = glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid))
        self.assertEqual(len(logs), 1, logs)
        with open(logs[0]) as h:
            self.assertIn("--- interrupted", h.read())
        self.assertEqual(self.mailbox("builders"), [])

    def test_a_request_with_no_work_order(self):
        rid, _ = self.file(request(cwd=self.P("builders"), user=self.user, wo="none"), wo=False)
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("-wo-", self.mailbox("builders")[0])


class Denying(Console):
    def test_deny_mails_the_reason_and_moves_it(self):
        rid, path = self.file(request(cwd="/", user="root"))
        code, out = self.factory("deny", rid, "not on this machine; ask for a container instead")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(path))
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % rid)))
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            self.assertIn("denied: not on this machine; ask for a container instead", h.read())
        with open(self.P("correspondence/builders/" + self.mailbox("builders")[0])) as h:
            letter = h.read()
        self.assertIn("denied: not on this machine; ask for a container instead", letter)
        self.assertNotIn("sudo", self.calls_text())

    def test_an_invalid_request_can_still_be_denied(self):
        rid, _ = self.file("garbage\n", slug="garbage")
        code, out = self.factory("deny", rid, "unreadable")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.mailbox("builders")), 1)

    def test_deny_needs_a_reason(self):
        rid, path = self.file(request(cwd="/", user="root"))
        for args in ((rid,), (rid, "  ")):
            with self.subTest(args=args):
                code, out = self.factory("deny", *args)
                self.assertEqual(code, 2, out)
                self.assertTrue(os.path.isfile(path))


if __name__ == "__main__":
    unittest.main()
