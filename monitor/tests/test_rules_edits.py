"""v17.4 (K4): the owner can see the millwright's rules edits. A rules edit is a commit in a crew repository in the one
form the fence allows the millwright (`git -C <repo> commit -m "<message>" -- CLAUDE.md`): a commit whose only path is
CLAUDE.md. Read from the repositories' logs, never a diff, never a path outside CLAUDE.md: the base measures count
`millwright.rules edits` a day, and Health lists the last ten (repository, short SHA, date, subject).
"""
import datetime
import os
import shutil
import subprocess
import tempfile
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import base_measures as B
import efficiency_records as R
from test_health_source import Base

UTC = datetime.timezone.utc


def git(repo, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid")
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout


def toy_repo(root, name="clock"):
    repo = os.path.join(root, name)
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    with open(os.path.join(repo, "CLAUDE.md"), "w") as h:
        h.write("@/roots/builders.md\n\n# clock\n")
    with open(os.path.join(repo, "tick.py"), "w") as h:
        h.write("x = 1\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "the first commit, both files", when="2026-10-01T10:00:00Z")
    with open(os.path.join(repo, "CLAUDE.md"), "a") as h:
        h.write("\nSee [[The Tick#^new]].\n")
    git(repo, "commit", "-q", "-m", "rules: re-point a citation (issues/2026-10-09-builders-a-stale-line.md)", "--",
        "CLAUDE.md", when="2026-10-10T09:00:00Z")
    with open(os.path.join(repo, "CLAUDE.md"), "a") as h:
        h.write("\nmore\n")
    with open(os.path.join(repo, "tick.py"), "a") as h:
        h.write("y = 2\n")
    git(repo, "commit", "-q", "-am", "a trade's commit touching CLAUDE.md and code", when="2026-10-11T09:00:00Z")
    with open(os.path.join(repo, "CLAUDE.md"), "a") as h:
        h.write("\nagain\n")
    git(repo, "commit", "-q", "-m", "rules: drop an obsolete ID", "--", "CLAUDE.md", when="2026-10-11T15:00:00Z")
    return repo


class Reader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rules-edits-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = toy_repo(self.tmp)

    def test_only_commits_whose_one_path_is_claude_md(self):
        got = R.rules_edits(self.repo)
        self.assertEqual([s for _, _, s in got], ["rules: re-point a citation (issues/2026-10-09-builders-a-stale-line.md)",
                                                  "rules: drop an obsolete ID"])
        self.assertTrue(all(len(sha) >= 7 and all(c in "0123456789abcdef" for c in sha) for _, sha, _ in got))

    def test_the_measure_a_day(self):
        rec = {"rules_edits": [{"repo": "clock", "t": t, "sha": sha, "subject": s} for t, sha, s in R.rules_edits(self.repo)]}
        days = B.days(rec, UTC)
        self.assertEqual(days["2026-10-10"]["millwright.rules edits"], 1)
        self.assertEqual(days["2026-10-11"]["millwright.rules edits"], 1)

    def test_the_records_carry_them_from_every_crew_repository(self):
        other = toy_repo(self.tmp, "store")
        vault = os.path.join(self.tmp, "vault")
        os.makedirs(vault)
        rec = R.read(vault, os.path.join(self.tmp, "mail"), os.path.join(self.tmp, "mail", "runs"), {}, "owner",
                     {self.repo: "builders", other: "builders"})
        self.assertEqual(sorted({e["repo"] for e in rec["rules_edits"]}), ["clock", "store"])
        self.assertEqual(len(rec["rules_edits"]), 4)


class HealthList(Base):
    def test_the_last_ten_newest_first(self):
        edits = [{"repo": "clock", "t": 1_790_000_000 + i * 3600, "sha": "abc%04d" % i, "subject": "rules: edit %d" % i}
                 for i in range(12)]
        src = self.source(rules_edits=lambda: edits)
        src.compute()
        got = src.document()[1]["rules_edits"]
        self.assertEqual(len(got), 10)
        self.assertEqual(got[0]["subject"], "rules: edit 11")
        self.assertEqual(set(got[0]), {"repo", "sha", "date", "subject"})
        self.assertRegex(got[0]["date"], r"^\d{4}-\d\d-\d\d$")

    def test_none_without_a_reader(self):
        src = self.source()
        src.compute()
        self.assertEqual(src.document()[1]["rules_edits"], [])


if __name__ == "__main__":
    unittest.main()
