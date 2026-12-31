"""projectversion.py -- the version of the project a factory builds (v2.0.0, part 1, K7; method/naming.md).

It follows the phases: closing phase 3 makes 0.3.0. The owner's signed close writes it in the board's record
(Board/record/versions/0.3.0.json) with the commit each repository of the crews stood at, in the one write that closes the phase, and
the kit then tags each of them v0.3.0 at that commit. A tag that is not there is owed, one that could not be made and one that is lost
alike: the watcher's pass looks, and makes it at the commit recorded, however far the branch has gone since. No tag is ever moved.

1.0.0 is the owner's own command, `factory board sign 1.0.0`: it shows what factory.toml's project.version_one asks of it and what
of that is not proven, and he decides.

Standard library only.
"""
import os
import subprocess

import board
import names as naming

ONE = "1.0.0"
FAULTS = (board.Refused, board.Unreadable, OSError)


def made(rec):
    """The record's versions, oldest first."""
    return sorted(rec.versions.values(), key=lambda v: naming.version_key(v["id"]))


def newest(rec, start):
    """The project's version now: the newest made, or the one it arrived with, whichever is later."""
    return max([start] + list(rec.versions), key=naming.version_key)


def coming(rec, start, phases):
    """{phase's number: the version its close makes}, for `phases`, the numbers of those still to close, taken in their order."""
    out, at = {}, newest(rec, start)
    for n in sorted(filter(naming.phase_number, phases), key=naming.phase_key):
        at = out[n] = naming.version_after(at, n)
    return out


def of_phases(rec):
    """{phase's number: the version its close made}."""
    return {str(v["phase"]): v["id"] for v in made(rec) if v.get("phase") is not None}


def _commit(repo, ref):
    try:
        got = board.git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    except OSError:
        return None
    return got.stdout.strip() if got.returncode == 0 and got.stdout.strip() else None


def _empty(repo):
    """Whether a repository has no commit at all; one git cannot read is not said to be empty."""
    try:
        got = board.git(repo, "rev-list", "--all", "--max-count=1")
    except OSError:
        return False
    return got.returncode == 0 and not got.stdout.strip()


def _crews(config):
    """{a repository's path, as the record says it: (its folder, its branch)}."""
    import fleetkit
    root = os.path.realpath(config.root)
    return {os.path.relpath(repo, root) if repo.startswith(root + os.sep) else repo: (repo, branch)
            for repo, branch in fleetkit.crew_repositories(config)}


def _new(config, version, phase, who, now):
    """A version's item: each repository of the crews with the commit its branch is at (None: no commit there yet). Refused, before
    anything is written, where a repository has the tag at another commit: the kit never moves one."""
    import spaces
    tag, repositories, taken = naming.version_tag(version), [], []
    for name in config.spaces:                    # v2.0.0 (part 2, K1): none is left out of a version in silence
        why = spaces.why_not(config, name)
        if why:
            raise board.Refused("sign: %s: put that right, or take its entry out of factory.toml, then sign again" % why)
    for path, (repo, branch) in sorted(_crews(config).items()):
        commit, there = _commit(repo, "refs/heads/" + branch), _commit(repo, "refs/tags/" + tag)
        if commit is None and not _empty(repo):
            raise board.Refused("sign: %s has work, but the kit finds no commit on its branch %s: set its space's `branch` in "
                                "factory.toml, or make it there, then sign again" % (path, branch))
        if there and there != commit:
            taken.append(path)
        repositories.append({"path": path, "commit": commit, "tagged": False})
    if taken:
        raise board.Refused("sign: %s has a tag %s already, at another commit, and the kit moves none: rename or delete it there, then "
                            "sign again" % (", ".join(taken), tag))
    return {"id": version, "phase": phase, "made": now, "by": who, "repositories": repositories}


def at_close(config, rec, p, who, now):
    """The version closing a phase makes, or None without a factory's settings (a test of the record alone)."""
    if config is None:
        return None
    return _new(config, naming.version_after(newest(rec, config.version), p["number"]), str(p["number"]), who, now)


def said(config, v):
    """What the owner reads of a version before he signs it."""
    return "the project's version will be %s, tagged in %s" % (v["id"], _count(sum(1 for r in v["repositories"] if r["commit"])) + "".join(
        "; " + line for line in _left_out(config)))


def _left_out(config):
    """v2.0.0 (part 2, K1): the repositories in the agents' folders that are no space, so in no version, named to the owner. -> [line]"""
    import spaces
    there = [os.path.relpath(repo, os.path.realpath(config.root)) for repo, _ in spaces.unlisted(config)]
    return ["not in it: %s, which no [spaces.<name>] of factory.toml names" % ", ".join(there)] if there else []


def _count(n):
    return "%d %s" % (n, "repository" if n == 1 else "repositories")


# ---------------------------------------------------------------- the tags

def _tags(repo):
    """{tag: the commit it is at} as the repository has them, whatever bytes a name is in; none where git cannot read it."""
    try:
        got = subprocess.run(["git", "-C", repo, "for-each-ref", "--format=%(refname:strip=2) %(objectname) %(*objectname)", "refs/tags"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return {}
    return {words[0]: words[-1] for words in (line.split() for line in got.stdout.splitlines()) if words}


def _owed(config, rec):
    """[(version, its repository, its folder)]: each tag that is not there at the commit recorded, or not said on the board to be, in a
    repository the crews still have."""
    versions = [(v, r) for v in made(rec) for r in v["repositories"] if r["commit"]]
    crews = _crews(config) if versions else {}
    there = {path: _tags(crews[path][0]) for path in {r["path"] for _, r in versions} if path in crews}
    return [(v, r, crews[r["path"]][0]) for v, r in versions if r["path"] in crews
            and not (r["tagged"] and there[r["path"]].get(naming.version_tag(v["id"])) == r["commit"])]


def _tag(v, r, repo):
    """Makes one tag, at the commit the record has. -> why it is not there, or None."""
    tag = naming.version_tag(v["id"])
    there = _commit(repo, "refs/tags/" + tag)
    if there is None:
        about = "phase %s closed" % v["phase"] if v.get("phase") is not None else "signed by %s" % v["by"]
        try:
            got = board.git(repo, "tag", "--annotate", "--no-sign", "--message", "Version %s: %s" % (v["id"], about), tag, r["commit"])
        except OSError as problem:
            return str(problem)
        there = _commit(repo, "refs/tags/" + tag)
        if there is None:
            return ((got.stderr or "").strip().splitlines() or ["git made no tag"])[-1][:200]
    return None if there == r["commit"] else "it has a tag %s at another commit" % tag


def _make(config, now, who="kit"):
    """Makes every tag that is owed, and records those that are there. -> ({version: the repositories tagged}, {version: [(repository,
    why it is not)]})."""
    vault, done, failed, new = config.vault_dir, {}, {}, False
    owed = _owed(config, board.load(vault))
    for v, r, repo in owed:
        why = _tag(v, r, repo)
        if why is None:
            done.setdefault(v["id"], []).append(r["path"])
            new = new or not r["tagged"]
        else:
            failed.setdefault(v["id"], []).append((r["path"], why))
    if new:
        with board.locked(vault):
            rec, items = board.load(vault), []
            for version, paths in done.items():
                item = dict(rec.versions[version])
                item["repositories"] = [dict(r, tagged=r["tagged"] or r["path"] in paths) for r in item["repositories"]]
                items.append(("versions", item))
            board._save_many(vault, rec, items, who, now, "tag", {"tagged": sum(len(paths) for paths in done.values())})
    return done, failed


def tag(config, now):
    """The tags just signed for, made. -> [what is said of each version]."""
    try:
        (done, failed), out = _make(config, now), []
    except FAULTS as problem:
        return ["its tags are not all recorded: %s; the watcher tries again at each pass" % problem]
    for version in sorted(set(done) | set(failed), key=naming.version_key):
        if version in done:
            out.append("version %s: tagged in %s" % (version, _count(len(done[version]))))
        out += ["version %s: not tagged in %s: %s; the watcher tries again at each pass" % (version, path, why)
                for path, why in failed.get(version, [])]
    return out + _left_out(config)


def tag_pass(config, now):
    """The watcher's: the tags still owed, made; one that cannot be is a finding on Health until it is. -> [(what, outcome)]."""
    if not board.exists(config.vault_dir):
        return []
    try:
        owed = _owed(config, board.load_cached(config.vault_dir))
    except (board.Unreadable, OSError):
        return []                                 # the floor's pass says so
    if not owed:
        return []
    import floor
    try:
        done, failed = _make(config, now)
    except FAULTS as problem:                     # the pass goes on: the floor, the planner and the rest come after it
        done, failed = {}, {}
        for v, r, _ in owed:
            failed.setdefault(v["id"], []).append((r["path"], "the board does not record it: %s" % problem))
    for version, whys in failed.items():
        for path, why in whys:
            floor.find(config, "%s %s" % (version, path), "version %s is not tagged in %s: %s" % (version, path, why), now,
                       cause={"kind": "version", "version": version, "path": path})
    return [(v, "tagged in %s" % p) for v in done for p in done[v]] + [(v, "not tagged in %s" % p) for v in failed for p, _ in failed[v]]


def stands(config, cause):
    """Whether a finding's tag is still owed."""
    try:
        return any((v["id"], r["path"]) == (cause.get("version"), cause.get("path"))
                   for v, r, _ in _owed(config, board.load_cached(config.vault_dir)))
    except (board.Unreadable, OSError):
        return True


# ---------------------------------------------------------------- 1.0.0

def needs(config, rec):
    """[(what the owner wrote down for 1.0.0, what the board knows of it, whether that is proven)]. A sentence names no requirement:
    it is his to judge."""
    import specreqs
    vault, out = config.vault_dir, []
    spec, conf, before = specreqs.read(vault), specreqs.conformance(vault, rec), specreqs.proved_before(vault)
    goals = {r["id"]: g for g, item in rec.goals.items() for r in board.requirements(item)}
    for words in config.version_one:
        rid = words.strip().lstrip("^")
        owner = naming.requirement_of(rid)
        if owner and naming.kind_of(owner[0]) == "goals":         # a goal renamed since he wrote it down is found by its former name
            rid = rid.replace(owner[0], rec.known().now(owner[0]), 1)
        got = specreqs.record(rec, rid, spec, conf, before) or (
            specreqs.taken_in(vault, rid, spec.get(rid)) if rid in spec or rec.goals.get(goals.get(rid), {}).get("front", {}).get("state") == "accomplished" else None)
        if got is not None:
            state = got["state"]
        elif rid in spec:
            state = "on no task"
        elif rid in goals:
            state = "proven" if rec.goals[goals[rid]]["front"].get("state") == "accomplished" else "its goal is not signed off"
        elif naming.REQUIREMENT_RE.fullmatch(rid) or " " not in rid:
            state = "no requirement of the spec or the board"
        else:
            state = "yours to judge: it names no requirement"
        out.append((words.strip(), state, state == "proven"))
    return out


def sign_one(config, version, who, now, confirm):
    """`factory board sign 1.0.0 [--confirm]`, the owner's. -> what it says: what he asked of 1.0.0 with what is not proven and the
    phases still open; confirmed, the version is made and tagged as a phase's is."""
    if version != ONE:
        raise board.Refused("sign: a phase and open or close (sign 3 close), or 1.0.0; every other version is made by a phase's close")
    vault = config.vault_dir
    with board.locked(vault):
        rec = board.load(vault)
        at = newest(rec, config.version)
        if naming.version_key(at) >= naming.version_key(ONE):
            raise board.Refused("sign: the project is at %s already" % at)
        asked = needs(config, rec)
        short = [(words, state) for words, state, ok in asked if not ok]
        out = ["the project is at %s" % at]
        out += ["proven: %s" % words for words, _, ok in asked if ok] + ["not proven: %s (%s)" % x for x in short]
        if not asked:
            out.append("nothing is written down for 1.0.0: list it in factory.toml, project.version_one")
        going = [str(p["number"]) for p in rec.phases.values() if p.get("opened") and not p.get("closed")]
        if going:
            out.append("still open: phase %s" % ", ".join(sorted(going, key=naming.phase_key)))
        item = dict(_new(config, ONE, None, who, now), not_proven=["%s (%s)" % x for x in short])
        if not confirm:
            return out + [said(config, item), "nothing is signed yet: factory board sign 1.0.0 --confirm"]
        board._save_many(vault, rec, [("versions", item)], who, now, "sign", {"version": ONE, "not proven": len(short)})
    return out + ["1.0.0: signed by %s" % who] + tag(config, now)
