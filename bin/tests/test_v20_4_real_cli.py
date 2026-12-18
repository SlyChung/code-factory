#!/usr/bin/env python3
"""v20.4 (K1): a check against the real CLI, where one is installed.

The CLI is started as `factory up` starts an agent (`claude -n <name>`, bin/factory-up), in a tmux pane on a tmux
server of the test's own, with a throwaway config folder (CLAUDE_CONFIG_DIR: its first-run screens marked done, and no
sign-in, so nothing is spent). A line is sent through the kit's one sender (typist.line) and shown to go in: the box
reads empty after it, and the line stands above the box, in the transcript.

A named skip where no CLI is installed, and where the CLI, with a fresh config, shows a sign-in screen instead of its
prompt (it then draws no box to type into). Any other screen with no box fails, with the screen.

    python3 -m unittest discover -s bin/tests -p 'test_v20_4_real_cli.py'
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
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)
import typist  # noqa: E402

CLAUDE = shutil.which("claude")
HAVE_TMUX = shutil.which("tmux") is not None
NAME = "job-7-vault"
LINE = "count the bins in store nine"


@unittest.skipUnless(CLAUDE, "the real CLI (claude) is not installed")
@unittest.skipUnless(HAVE_TMUX, "tmux is not installed")
class RealCli(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rc", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        work, cfg, sock = (os.path.join(self.tmp, d) for d in ("work", "cfg", "tx"))
        for d in (work, cfg, sock):
            os.makedirs(d)
        with open(os.path.join(cfg, ".claude.json"), "w") as h:
            json.dump({"hasCompletedOnboarding": True, "theme": "dark",
                       "projects": {work: {"hasTrustDialogAccepted": True}}}, h)
        self.env = dict(os.environ, TMUX_TMPDIR=sock, CLAUDE_CONFIG_DIR=cfg)
        for k in ("TMUX", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
            self.env.pop(k, None)
        saved = {k: os.environ.get(k) for k in ("TMUX_TMPDIR", "TMUX")}
        os.environ["TMUX_TMPDIR"] = sock
        os.environ.pop("TMUX", None)

        def restore():
            subprocess.run(["tmux", "kill-server"], capture_output=True, env=self.env)
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        cmd = "cd %s && exec %s -n %s" % (work, CLAUDE, NAME)        # as bin/factory-up starts an agent
        r = subprocess.run(["tmux", "new-session", "-d", "-s", NAME, "-x", "120", "-y", "40", cmd],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.target = NAME + ":"

    def screen(self):
        return typist.capture("tmux", self.target) or ""

    def plain(self):
        return "\n".join(typist.OTHER_ESCAPE.sub("", typist.SGR.sub("", ln)) for ln in self.screen().split("\n"))

    def wait_box(self, seconds=40):
        end, trusted = time.monotonic() + seconds, False
        while time.monotonic() < end:
            if typist.box(self.screen()) is not None:
                return True
            text = self.plain()
            if "trust this folder" in text and not trusted:   # a CLI that ignores the trust kept in its config
                typist.key("tmux", self.target, "Down")
                time.sleep(0.5)
                typist.key("tmux", self.target, "Enter")
                trusted = True
            time.sleep(0.5)
        return False

    def test_a_line_sent_through_the_typist_goes_in(self):
        if not self.wait_box():
            text = self.plain()
            if any(w in text.lower() for w in ("log in", "login", "sign in", "select login method")):
                self.skipTest("the CLI shows a sign-in screen with a fresh config: no box to type into")
            self.fail("no input box on the real CLI's screen:\n" + text[-2000:])
        version = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True, env=self.env).stdout.strip()
        sys.stderr.write("\n  the real CLI: %s\n" % version)
        self.assertIn(NAME, self.plain(), "the session's name is drawn on the box's top rule")
        outcome, detail = typist.line("tmux", self.target, NAME, LINE, pause=1.0, tries=3)
        self.assertEqual(outcome, typist.SUBMITTED, detail)
        self.assertEqual(typist.box(self.screen()), "")
        end = time.monotonic() + 10
        while time.monotonic() < end and LINE not in self.plain():
            time.sleep(0.5)
        above = self.plain().split(NAME)[0]
        self.assertIn(LINE, above, "the line stands in the transcript, above the box")


if __name__ == "__main__":
    unittest.main()
