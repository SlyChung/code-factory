#!/usr/bin/env python3
"""v19.4 (K4): the merge orders' part of `factory apply kit v19.4` on a running factory.

Before the install the merge trigger typed each merge into the inspector's session, which checked every commit since
the last one it checked there; nothing but its conformance record says which that was. At the install, for each crew
repository:

- the commit the inspector last checked there is the newest commit of the conformance record (a row's Commit, a note's
  `accepted:`, short or whole) on the repository's tracked branch; it is recorded as the repository's baseline
  (theloop.baseline_path), which theloop.merge_orders reads until the first merge order there is done;
- the branch's head is recorded as the merge trigger records a merge.

The loop's next pass makes one merge order from the baseline to the head, so a merge typed before the install and not
yet checked is covered, and none when the head is the baseline: a commit already checked makes no order. A repository
with nothing checked on record gets one order from nothing; one with no commit, none. Run again, it makes no second.
"""
import json
import os
import re
import subprocess

SHA = re.compile(r"^[0-9a-f]{7,40}$")
ACCEPTED = re.compile(r"^accepted:\s*([0-9a-f]{7,40})\s*$", re.M)


def _git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def conformance_commits(config):
    """Every commit the conformance record names, as written (short or whole), each once, in name order."""
    folder = os.path.join(config.vault_dir, "Conformance")
    out = []
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as h:
                text = h.read()
        except (OSError, UnicodeDecodeError):
            continue
        found = ACCEPTED.findall(text)
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.lstrip().startswith("|") and len(cells) >= 4 and SHA.match(cells[3]):
                found.append(cells[3])
        out.extend(c for c in found if c not in out)
    return out


def last_checked(repo, head, commits):
    """The newest of commits that is the head or before it on its branch, whole; None for none."""
    best, best_n = None, None
    for c in commits:
        full = _git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}")
        if not full or subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", full, head],
                                      capture_output=True).returncode != 0:
            continue
        n = _git(repo, "rev-list", "--count", "%s..%s" % (full, head))
        if n is not None and (best_n is None or int(n) < best_n):
            best, best_n = full, int(n)
    return best


def found(config):
    """[(repository, head or None, last checked or None)] for every crew repository, in name order."""
    import fleetkit
    commits = conformance_commits(config)
    out = []
    for repo, branch in sorted(fleetkit.crew_repositories(config)):
        head = _git(repo, "rev-parse", "--verify", "--quiet", "refs/heads/%s^{commit}" % branch)
        out.append((repo, head, last_checked(repo, head, commits) if head else None))
    return out


def plan_lines(found_):
    out = []
    for repo, head, last in found_:
        if head is None:
            out.append("merge orders: %s: none (no commit on its branch)" % repo)
        elif head == last:
            out.append("merge orders: %s: none, its head %s is checked (the conformance record)" % (repo, head[:12]))
        elif last:
            out.append("merge orders: %s: one, %s..%s (checked there last, from the conformance record)"
                       % (repo, last[:12], head[:12]))
        else:
            out.append("merge orders: %s: one, to %s (nothing checked there on record)" % (repo, head[:12]))
    return out


def apply(config, found_):
    """The baselines, then each head recorded as the trigger records a merge (each file written whole)."""
    import fleetkit
    import theloop
    folder = theloop.merges_dir(config)
    os.makedirs(folder, exist_ok=True)
    base = theloop.baselines(config)
    base.update({repo: last for repo, head, last in found_ if last})
    _write(theloop.baseline_path(config), json.dumps(base, indent=1, sort_keys=True) + "\n")
    for repo, head, _ in found_:
        if head:
            _write(os.path.join(folder, fleetkit.record_name(repo)), "%s %s\n" % (head, repo))


def _write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        h.write(text)
    os.replace(tmp, path)
