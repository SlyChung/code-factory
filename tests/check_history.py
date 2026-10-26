#!/usr/bin/env python3
"""The history check: no personal pattern in any commit.

Scans, across every commit reachable from any ref: each text blob once, each commit message, and each author and
committer email. Names are not scanned: the author name stays as it is (the owner's decision, M7). Patterns are the personal part of the deny-list (tests/denylist.py). Prints, for each hit,
the commit or blob, the path, the line number and the pattern's index, never the matched text. Exit 0 clean, 1 hits.

    python3 tests/check_history.py
"""
import subprocess
import sys

import denylist


def git(*args, data=None):
    return subprocess.run(["git", "-C", str(denylist.REPO)] + list(args), input=data, capture_output=True, check=True).stdout


def blobs():
    """-> {blob sha: first path seen} for every blob in every commit."""
    seen = {}
    for line in git("rev-list", "--objects", "--all").decode().splitlines():
        sha, _, path = line.partition(" ")
        if path and sha not in seen:
            seen[sha] = path
    kinds = git("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                data="\n".join(seen).encode() + b"\n").decode().splitlines()
    return {k.split()[0]: seen[k.split()[0]] for k in kinds if k.split()[1] == "blob"}


def scan(text, pats):
    for n, line in enumerate(text.splitlines(), 1):
        for i, p in enumerate(pats):
            if p.search(line):
                yield n, i


def main():
    pats = denylist.patterns(personal_only=True)
    hits = 0
    for sha, path in sorted(blobs().items(), key=lambda kv: kv[1]):
        raw = git("cat-file", "blob", sha)
        if b"\0" in raw[:8000]:
            continue
        for n, i in scan(raw.decode("utf-8", "replace"), pats):
            hits += 1
            print("blob %s %s:%d pattern %d" % (sha[:12], path, n, i))
    log = git("log", "--all", "--format=%H%x00%ae%x00%ce%x00%B%x1e").decode("utf-8", "replace")
    for record in filter(str.strip, log.split("\x1e")):
        sha, *people, message = record.strip("\n").split("\x00")
        for n, i in scan("\n".join(people) + "\n" + message, pats):
            hits += 1
            print("commit %s %s line %d pattern %d" % (sha[:12], "author/committer email" if n <= 2 else "message", n, i))
    commits = len(git("rev-list", "--all").split())
    print("history check: %d commits, %d patterns, %d hits" % (commits, len(pats), hits))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
