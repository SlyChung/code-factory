#!/usr/bin/env python3
"""v2.0.0 (part 3's close): two orders in one space, with a planted conflict, from the pick to the push, by the commands and processes a
factory runs: each agent's `factory` in its own session, the watcher's own processes for the merge and the push, git, the root-owned helper
(its check of who calls it given: test_v2_0_0_pushing) and a bare remote.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_pick_to_push.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import answers  # noqa: E402
import session as S  # noqa: E402
from test_v2_0_0_copies import CLOCK, TEST, git  # noqa: E402
from test_v2_0_0_pushing import Pushing  # noqa: E402
import names as naming  # noqa: E402


class PickToPush(Pushing):
    def factory(self, *args, where="builders", ok=True):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_PROJECT_DIR")}
        if args[:2] == ("board", "rule"):
            args = ("board",) + tuple(answers.args(self.board, self.vault, self.root, args[1:]))
        r = S.factory(list(args), os.path.join(self.root, where), dict(env, FACTORY_TOML=self.toml, CLAUDECODE="1"))
        self.assertEqual(r.returncode == 0, ok, "%s: %s%s" % (args, r.stdout, r.stderr))
        return r.stdout + r.stderr

    def watcher(self, mod):
        """One pass of the watcher's, and the process it began, to its end."""
        got = getattr(mod, mod.__name__ + "_pass")(self.config(), time.time())
        for p in list(mod.RUNNING):
            self.assertEqual(p.wait(120), 0)
        return got

    def test_the_whole_way(self):
        self.write_config(self._extra + '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n')
        os.makedirs(os.path.join(self.root, "inspector"), exist_ok=True)
        self.to()
        self.setup()
        a, b = self.order("one-thing"), self.order("another-thing")
        self.factory("board", "pick", a)
        self.do("pick", b)                                       # the owner's, whom no place holds back
        for words in ("The clock says the hour", "The clock says the minute"):
            self.board.add_requirement(self.vault, self.task, words, "planner", time.time())

        def test(n, what, value):
            return ("import pytest\n" + TEST % value).replace("class Hour", "\n@pytest.mark.req(\"%s\")\nclass %s" % (
                naming.requirement(self.task, n), what.title())).replace("hour", what)
        hour, minute = CLOCK % 2, (CLOCK % 30).replace("hour", "minute")
        said = {a: {"src/clock/__init__.py": hour + "\n\n# the hour\n", "tests/test_clock.py": test(1, "hour", 2)},
                b: {"src/clock/__init__.py": CLOCK % 1 + "\n\n" + minute, "tests/test_minute.py": test(2, "minute", 30)}}
        for oid in (a, b):
            at = self.factory("copy", oid).splitlines()[0]
            self.assertEqual(at, self.at(oid))
            self.write(at, said[oid])
            self.assertIn("it counts", self.factory("copy", "test", oid))
            sha = self.commit(at)
            self.factory("board", "done", oid, "--commit", sha)
        for oid in (a, b):
            self.factory("board", "rule", oid, "confirm", where="inspector")
        self.assertEqual([self.o(x)["status"] for x in (a, b)], ["confirmed", "confirmed"])
        self.watcher(self.merging)
        self.assertEqual([self.o(x)["status"] for x in (a, b)], ["done", "open"])
        self.watcher(self.pushing)
        self.assertEqual(self.there(), self.o(a)["report"]["commit"], "the first is on the remote while the second is put right")

        self.factory("board", "pick", b)
        self.assertIn("came back from its merge (1 of 3): it conflicts", self.factory("board", "brief", b))
        at = self.at(b)
        subprocess.run(["git", "-C", at, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "merge", "-q", "main"], capture_output=True)
        self.write(at, {"src/clock/__init__.py": hour + "\n\n" + minute})
        sha = self.commit(at, "both")
        self.assertIn("it counts", self.factory("copy", "test", b))
        self.factory("board", "done", b, "--commit", sha)
        self.assertIn("inspect only what changed since", self.factory("board", "brief", b, where="inspector"))
        self.factory("board", "rule", b, "confirm", where="inspector")
        self.watcher(self.merging)
        self.watcher(self.pushing)
        self.assertEqual((self.o(b)["status"], self.main(), self.there()), ("done", sha, sha))
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 0, "no copy is left")
        self.assertEqual(self.health(time.time()), [])
        with open(os.path.join(self.merging.folder(self.config()), "figures.jsonl")) as h:
            did = [(x["what"], x.get("order")) for x in map(json.loads, h) if x["what"] != "full"]
        self.assertEqual(did, [("merged", a), ("back", b), ("merged", b)], "nothing twice, nothing lost")


if __name__ == "__main__":
    unittest.main()
