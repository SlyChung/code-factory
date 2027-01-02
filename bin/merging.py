#!/usr/bin/env python3
"""merging.py -- v2.0.0 (part 3, K2): the kit merges each order's work, one at a time for each space.

An order that worked in its own copy (bin/copies.py) is not over when it is confirmed: it is `confirmed`, and done once it is merged. In
the copy, from the commit that was confirmed, the kit:

  1. brings in the space's branch, if it has moved;
  2. scans every file the merge would bring into the branch, those of each commit on the way too, for secrets and for data;
  3. runs the space's whole suite there; for an order marked `contract`, the suite of each space that relies on it too;
  4. moves the space's branch on to what was tested, only ever forward.

So the space's branch is never red, and nothing reaches it that was not confirmed, or made by the kit from what was. A conflict or a red
suite puts the order back on its room's list, first, saying which; that is no denial. board.merges_before_stuck times for one order is
stuck. What the scan finds stops the order for the vault and the owner to decide: a place and a kind, never the value.

A process of its own does it, one for each space, begun by the watcher; the record beside the versions', in <tools_dir>/merging/:
  <space>.json   what is under way: {"order", "before", "result"} written before the branch moves, and {"waits"} when it cannot go on
  <space>.lock   held by the process that works; it goes with it
  <space>.log    what the program that merges there said
  merged.jsonl   a line for each merge: the commits before and after, so the inspector gets no merge order for what it ruled on
What the suites said at an order's last merge is beside its copy, <copies_dir>/<space>/<order>.log.
Stopped anywhere and begun again, it does the steps over, and the last one only if the branch has not moved to the result.
Standard library only.
"""
import contextlib
import fcntl
import glob
import fnmatch
import json
import os
import re
import subprocess
import sys
import time

BEGAN = time.time()             # before any file of the kit is read (restarts.read_whole)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [p for p in (HERE, os.path.join(os.path.dirname(HERE), "hooks")) if p not in sys.path]
import copies  # noqa: E402
import names as naming  # noqa: E402
import outgoing  # noqa: E402

RED_SECONDS = 3600           # one that waits for what a suite said is not tried again sooner where nothing has changed
RETRY_SECONDS = 300          # after a merge that could not go on
MOST_LOOKS = 5               # the times the branch may move during a merge's suite before it waits for the next pass
ME = ("-c", "user.name=factory", "-c", "user.email=factory@localhost", "-c", "commit.gpgsign=false", "-c", "rerere.enabled=false",
      "-c", "merge.conflictStyle=merge", "-c", "core.editor=true")


class Waits(Exception):
    """The merge cannot go on now, and it is nothing of the order's: tried again by itself."""


class WaitsAlone(Waits):
    """Something is in this order's own way: the next may go."""


class NotPut(WaitsAlone):
    """git cannot make the order's copy as a fresh one is."""


class Red(WaitsAlone):
    """The space's suite does not pass on its branch, whatever the order did."""


class Back(Exception):
    """The order goes back to its room. kind: conflict or suite."""

    def __init__(self, kind, why):
        super().__init__(why)
        self.kind = kind


class Found(Exception):
    """The scan found what must not enter git: [(place, kind)]."""


def folder(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "merging")


def _file(config, space, end):
    return os.path.join(folder(config), space + end)


def read_state(config, space):
    try:
        with open(_file(config, space, ".json"), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(config, space, state):
    os.makedirs(folder(config), exist_ok=True)
    at = _file(config, space, ".json")
    with open(at + ".tmp", "w", encoding="utf-8") as h:
        json.dump(state, h, sort_keys=True)
        h.flush()
        os.fsync(h.fileno())
    os.replace(at + ".tmp", at)


@contextlib.contextmanager
def only_one(config, space):
    """Yields whether this space's merges are ours."""
    os.makedirs(folder(config), exist_ok=True)
    with open(_file(config, space, ".lock"), "a") as h:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


@contextlib.contextmanager
def same_versions(config):
    """No change of a library's version is made meanwhile, and none is under way: what is tested here is what is in use after it. Merges
    of several spaces go on beside each other."""
    import versions
    os.makedirs(versions.folder(config), exist_ok=True)
    with open(os.path.join(versions.folder(config), "merges"), "a") as h:
        with open(os.path.join(versions.folder(config), "lock"), "a") as change:       # a change that waits for the merges goes first
            fcntl.flock(change, fcntl.LOCK_SH)
            fcntl.flock(h, fcntl.LOCK_SH)
        yield


# ---------------------------------------------------------------- what waits, and what was merged

def waiting(rec, space):
    """The orders to merge there, the one confirmed first ahead; those that wait on a red branch come last: another may put it right."""
    return sorted((o for o in rec.orders.values() if o.get("status") == "confirmed" and (o.get("copy") or {}).get("space") == space),
                  key=lambda o: (bool((o.get("merge") or {}).get("red")), o.get("since") or 0, naming.sort_key(o["id"])))


def merged(config):
    """{(repository, the commit before): the commit after} of each of the kit's own merges."""
    out = {}
    with contextlib.suppress(OSError), open(os.path.join(folder(config), "merged.jsonl"), encoding="utf-8", errors="replace") as h:
        for line in h:
            with contextlib.suppress(ValueError, KeyError, TypeError):
                m = json.loads(line)
                if m.get("ruled"):
                    out[m["repo"], m["before"]] = m["after"]
    return out


def past(done, repo, commit):
    """The commit the branch stood at after the kit's own merges that followed this one: the inspector ruled on each of those."""
    if commit is None:                               # nothing checked there yet: from where the kit's first merge began
        commit = next((before for r, before in done if r == repo), None)
    seen = set()
    while (repo, commit) in done and commit not in seen:
        seen.add(commit)
        commit = done[repo, commit]
    return commit


def _say_merged(config, line):
    at = os.path.join(folder(config), "merged.jsonl")
    with contextlib.suppress(OSError), open(at, encoding="utf-8") as h:
        for had in h:
            with contextlib.suppress(ValueError):
                if json.loads(had).get("after") == line["after"] and json.loads(had).get("order") == line["order"]:
                    return
    with open(at, "a", encoding="utf-8") as h:
        h.write(json.dumps(line, sort_keys=True) + "\n")


# ---------------------------------------------------------------- the scan

DATA_NAMES = ("*.db", "*.sqlite", "*.sqlite3", "*.db3", "*.mdb", "*.accdb", "*.parquet", "*.feather", "*.pkl", "*.pickle", "*.dump", "*.sql.gz",
              "*.bak", "*.pcap", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx")
DATA_STARTS = (b"SQLite format 3\0", b"PAR1", b"PGDMP")
MOST_ASIDE = 3                            # copies of one order that git could not clean, set aside
HALF_SECONDS = 60                         # a git lock younger than this may be somebody's at work
MOST_BYTES = 5 * 1024 * 1024
KEY_RE = re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}|"
                    rb"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}|\bxox[abprs]-[A-Za-z0-9-]{20,}|\bAIza[0-9A-Za-z_-]{35}\b|\bglpat-[A-Za-z0-9_-]{20,}")


def _allowed(path, allows):
    import inspections
    return any(inspections._under(path, a) for a in allows)          # written as `strict` writes them


def _brought(where, since, after):
    """[(path, blob, commit)] of every file each commit to `after`, without `since`, has otherwise than each commit it came from: what one adds
    and the next takes out is in the history too, and one file's contents under two names are two. The newest commit first."""
    got = copies.git(where, "-c", "log.showSignature=false", "log", "-c", "--raw", "--no-renames", "--no-abbrev", "-z", "--format=%H", after, "--not", *since)
    if got.returncode:
        raise Waits("git cannot list what would be merged: %s" % got.stderr.strip()[-200:])
    out, sha, words = [], None, iter(got.stdout.split("\0"))
    for word in words:
        word = word.strip("\n")
        if word.startswith(":"):                      # ":::<modes> <blobs> <what>", as many colons as it had parents; its path is the next
            parents, fields, path = len(word) - len(word.lstrip(":")), word.lstrip(":").split(" "), next(words)
            mode, blob = fields[parents], fields[2 * parents + 1]
            if mode not in ("000000", "160000"):      # not gone, and no submodule
                out.append((path, blob, sha))
        elif word:
            sha = word
    return out


def _cat(where, *args, **more):
    got = copies.raw(where, "cat-file", *args, **more)
    if got.returncode:
        raise Waits("git cannot read what would be merged: %s" % got.stderr.decode(errors="replace").strip()[-200:])
    return got.stdout


def _committed(config, path, space, before, pushed=None):
    """What a space's branch holds of a file in its folder, or in a copy of it: b"" where it holds none. pushed: {a space: the commit that is
    out}, this one's too, where the question is what is out already, and not what is in git."""
    import order_copies
    real = os.path.realpath(path)
    real = order_copies.in_space(config, real) or real
    for name, s in config.spaces.items():
        if order_copies.under(real, s["dir"]):
            at = pushed.get(name) or NOTHING if pushed is not None else before or NOTHING if name == space else "refs/heads/" + s["branch"]
            got = copies.raw(s["dir"], "cat-file", "blob", "%s:%s" % (at, os.path.relpath(real, s["dir"])))
            return got.stdout if got.returncode == 0 else b""
    return b""


NOTHING = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"          # the tree with no file in it, which git knows without having it


def shapes_of(config, space, before, pushed=None):
    """What must not enter git, as one pattern: keys by their shape, and the values of the factory's own secrets."""
    known = set()
    for path in [p for p, near in outgoing.secret_files(config).items() if near]:
        try:
            public = _committed(config, path, space, before, pushed)          # what git holds already is no secret of the factory's
            known |= {v for v in (x.encode(errors="surrogatepass") for x in outgoing.secrets(path)) if v not in public}
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as problem:
            raise Waits("one of the factory's own files of secrets, %s, cannot be read, so nothing shows its values are not in the work: %s" % (
                path, type(problem).__name__))
    return re.compile(b"|".join([KEY_RE.pattern] + [rb"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(v) for v in sorted(known)]))


def scan(config, space, where, before, after, libraries=True, pushed=None):
    """[(place, kind)]: what the commits after `before` (None: all there are), to `after`, would bring into git that must not be there. What
    cannot be read is no pass: raises Waits. libraries: the commits its submodules are moved on to as well.
    pushed: as _committed has it."""
    return _scan_in(where, before or NOTHING, after, [before] * bool(before), shapes_of(config, space, before, pushed), config.spaces[space]["scan_allows"], "", libraries)


def _scan_in(where, before, after, since, shapes, allows, top, libraries=True):
    """scan(), in one repository, and in each submodule there that moves on. top: where it is in the space."""
    import never_served
    new = {}
    for path, blob, sha in _brought(where, since, after):
        new[path, blob] = sha                         # the oldest commit that has it so
    sizes = _cat(where, "--batch-check=%(objecttype) %(objectsize)", input="".join(b + "\n" for _, b in new).encode()).decode().splitlines()
    if len(sizes) != len(new) or not all(s.startswith("blob ") for s in sizes):
        raise Waits("git cannot read every file that would be merged")
    blobs = sorted((path, blob, int(s.split()[1]), sha) for ((path, blob), sha), s in zip(new.items(), sizes))

    def held(path):
        """The file the branch has there: (its blob, its size), or (None, 0): a folder or a submodule is none."""
        said = copies.git(where, "ls-tree", "-lz", before, "--", ":(literal)" + path).stdout.split("\t")[0].split()
        return (said[2], int(said[3])) if len(said) == 4 and said[1] == "blob" else (None, 0)

    moved = {}                                        # {a file the order moved or copied: where the branch holds it}
    there = {}
    for line in filter(None, copies.git(where, "ls-tree", "-rz", before).stdout.split("\0")):
        there.setdefault(line.split("\t")[0].split()[-1], line.split("\t", 1)[1])
    renames = copies.git(where, "diff", "-M", "--diff-filter=R", "--name-status", "-z", before, after).stdout.split("\0")
    for n in range(0, len(renames) - 2, 3):
        moved[renames[n + 2]] = renames[n + 1]

    def by_name(path):
        name = os.path.basename(path).lower()
        if never_served.secret_name(name) and not name.endswith(outgoing.NO_SECRETS):
            return "a file that holds secrets, by its name"
        return "a file of data, by its name" if any(fnmatch.fnmatchcase(name, p) for p in DATA_NAMES) else None

    out = []
    said = copies.git(where, "rev-list", after, "--not", *since)
    if said.returncode:
        raise Waits("git cannot list the commits that would be merged: %s" % said.stderr.strip()[-200:])
    for sha in said.stdout.split():
        if "commit/" + sha[:12] in allows:
            continue
        head, _, text = _cat(where, "commit", sha, stdin=subprocess.DEVNULL).partition(b"\n\n")           # what it says, not whose it is
        if shapes.search(text) or any(shapes.search(t) for t in re.findall(rb"(?m)^mergetag .*(?:\n .*)*", head)):      # a tag merged is in it whole
            out.append(("the message of commit %s%s" % (sha[:12], " in " + top.rstrip("/") if top else ""), "a key, or a value of one of the factory's secret files"))
    for path, blob, size, sha in blobs:
        if _allowed(top + path, allows):
            continue
        had, was = held(path)                         # what the branch holds there already is not this order's to answer for
        kind = place = None
        if not had:
            kind, was_at = by_name(path), there.get(blob) or moved.get(path)
            if was_at:                                # moved: nothing new enters git, but under a name that says what it is not said to be
                had, was = held(was_at)
                kind = None if kind == by_name(was_at) else kind
        if not kind and size > MOST_BYTES >= was:
            kind = "a file of %d MB: data, or something built" % (size // 1024 // 1024)
        if not kind:
            text = _cat(where, "blob", blob, stdin=subprocess.DEVNULL)
            before_it = _cat(where, "blob", had, stdin=subprocess.DEVNULL) if had else b""
            if text.startswith(DATA_STARTS) and not before_it.startswith(DATA_STARTS):
                kind = "a file of data"
            else:
                old = {m.group() for m in shapes.finditer(before_it)}
                m = next((m for m in shapes.finditer(text) if m.group() not in old), None)
                if m:
                    place = ":%d" % (text.count(b"\n", 0, m.start()) + 1)
                    kind = "a key, by its shape" if KEY_RE.fullmatch(m.group()) else "a value of one of the factory's secret files"
        if kind:
            path += place or ""
            out.append(("%s%s (commit %s)" % (top, path, sha[:12]), kind))
    for path, had, has in copies.moved_on(where, before, after) if libraries else []:            # what no remote of its own has yet is the order's, and goes into the space's
        lib = os.path.join(where, path)
        if path not in copies.submodule_paths(where) or copies.commit(lib, has) is None:
            if top:                                   # a library's own: what is not in the copy goes into nothing from it
                continue
            raise WaitsAlone("the submodule %s is not in its copy at the commit it is moved to, so what that holds cannot be scanned" % (top + path))
        had = had if had and copies.commit(lib, had) else None
        out += _scan_in(lib, had or NOTHING, has, [had] * bool(had) + ["--remotes"], shapes, allows, top + path + "/")
    return out


# ---------------------------------------------------------------- one merge

def _ready(config, space):
    """The space's folder takes the merge: raises Waits, saying what is in the way."""
    import spaces
    s = config.spaces[space]
    why = spaces.why_not(config, space)
    if why:
        raise Waits(why)
    why = not_as_committed(s)
    if why:
        raise Waits(why)
    return s


def not_as_committed(s):
    """Why a space's own folder takes no merge as it stands, or None: it is on its branch, as that was committed."""
    on = copies.git(s["dir"], "symbolic-ref", "--quiet", "HEAD").stdout.strip()
    if on != "refs/heads/" + s["branch"]:
        return "%s, its own folder, is not on its branch %s: check it out there, `git -C %s switch %s`" % (s["dir"], s["branch"], s["dir"], s["branch"])
    dirty = copies.dirty(s["dir"], "--untracked-files=no", "--ignore-submodules=all").split("\n")[0]
    return "%s, its own folder, has changes nobody committed (%s): only the kit writes there; commit or undo them" % (s["dir"], dirty.strip()) if dirty.strip() else None


def _no_lock(at, young=HALF_SECONDS):
    """git's lock in a work tree goes, where no git can still hold it: it is as old as that. -> whether there is none."""
    lock = os.path.join(at, copies.git(at, "rev-parse", "--git-path", "index.lock").stdout.strip() or ".git/index.lock")
    with contextlib.suppress(FileNotFoundError):
        if time.time() - os.path.getmtime(lock) < young:
            return False
        os.remove(lock)
    return True


def _undo_half(config, space):
    """A process killed while it moved the branch on leaves some of the result's files in the space's folder, and maybe git's lock: they are
    taken back where all that is there is the kit's own. Anything else stays, and _ready says it."""
    s, state = config.spaces[space], read_state(config, space)
    before, result, at = state.get("before"), state.get("result"), s["dir"]
    if not before or not result or before == result or copies.commit(at, "refs/heads/" + s["branch"]) != before:
        return
    if not _no_lock(at):
        return
    names = [n for n in copies.git(at, "diff", "--name-only", "--no-renames", "--ignore-submodules=all", "-z", before, result).stdout.split("\0") if n]
    dirty = copies.git(at, "diff", "--name-only", "--no-renames", "--ignore-submodules=all", "-z", "HEAD").stdout.split("\0")
    if copies.commit(at) != before or not {n for n in dirty if n} <= set(names):
        return
    new = []
    for name in names:
        path = os.path.join(at, name)
        if not os.path.lexists(path):
            continue
        if os.path.isdir(path) and not os.path.islink(path):
            return
        held = os.readlink(path).encode() if os.path.islink(path) else open(path, "rb").read()
        was, now = ([r.stdout for r in (copies.raw(at, "cat-file", how, "%s:%s" % (c, name)) for how in ("blob", "--filters")) if r.returncode == 0]
                    for c in (before, result))       # as it is committed, and as git writes it there: line ends, a filter
        if not (held in was or any(n.startswith(held) for n in now)):
            return
        if not was:
            new.append(path)
    for path in new:                                  # git moves over no file it does not know
        os.remove(path)
    copies.git(at, "reset", "-q", "--hard", before)


def _copy_at(config, o, commit):
    """The order's copy at that commit, as _put_at."""
    c, s = o["copy"], config.spaces[o["copy"]["space"]]
    at = copies.path(config, o)
    with copies.lock(config):
        if not copies._of(at, s["dir"]):
            if os.path.lexists(at):
                copies.set_aside(at, time.time())
            try:
                copies._add(s, at, c)
            except copies.Refused as problem:
                raise WaitsAlone(str(problem)) from None
    copies.note_env(config, c["name"], at, "refs/heads/" + s["branch"])
    try:
        _put_at(config, o, at, commit)
    except NotPut as problem:                         # another user's file in it, say (a run as root, a container): it is set aside, and made again
        if len(glob.glob(glob.escape(at) + ".broken-*")) >= MOST_ASIDE:
            raise
        try:
            with copies.lock(config):
                copies.keep_commits(at, c["name"], s["dir"])         # all else is where it goes
                copies.set_aside(at, time.time())
                copies._add(s, at, c)
        except (copies.Refused, OSError) as also:
            raise WaitsAlone("%s; and it could not be made again: %s" % (problem, also)) from None
        _put_at(config, o, at, commit)
    return at


def _put_at(config, o, at, commit):
    """A copy at that commit, on no branch, and as a fresh one would be: what git ignores is gone too, or the space's branch could lack
    what only this copy has. What its settings files held is noted before (copies.note_env)."""
    c = o["copy"]
    free = _no_lock(at)                               # of a merge or a suite that was killed: nobody else writes here now
    copies.unhide(at)
    copies.opened(at)
    for args in (("merge", "--abort"), ("checkout", "-q", "-f", "--detach", commit), ("clean", "-qffdx")):
        got = copies.git(at, *args)
        if got.returncode and args[0] != "merge":
            raise (NotPut if free else WaitsAlone)("the copy of %s cannot be put at %s: %s" % (o["id"], commit[:12], " ".join(got.stderr.split())[:200]))
    _clean_submodules(at, "-qffdx")
    _its_submodules(c["space"], at, config.spaces[c["space"]]["dir"], WaitsAlone)


def _clean_submodules(at, how):
    """git cleans a work tree and never the submodules in it."""
    for lib in copies.submodule_folders(at):
        copies.git(lib, "reset", "-q", "--hard")
        copies.git(lib, "clean", how)


PENDING = "pending-requirements.txt"                  # testing/factory_req.py's list: every tests order adds to it, every code order takes from it


def _pending_too(at):
    """A merge that stopped over the pending list alone is ended with what both sides made of it: the lines of each, without those either took
    out. -> whether it is. Not where both changed the line of one requirement."""
    if copies.git(at, "diff", "--name-only", "--diff-filter=U", "-z").stdout.split("\0") != [PENDING, ""]:
        return False
    sides = [copies.raw(at, "cat-file", "blob", ":%d:%s" % (n, PENDING)) for n in (1, 2, 3)]
    if any(s.returncode for s in sides[1:]):         # one of them took the list away
        return False
    base, theirs, ours = [s.stdout.decode(errors="surrogateescape").splitlines() if s.returncode == 0 else [] for s in sides]          # the branch's first
    lines = [l for l in ours if l in theirs or l not in base or not l.strip()] + [l for l in theirs if l.strip() and l not in base and l not in ours]
    ids = [l.split()[0] for l in lines if l.strip() and not l.lstrip().startswith("#")]
    if len(set(ids)) != len(ids):
        return False
    with open(os.path.join(at, PENDING), "w", encoding="utf-8", errors="surrogateescape", newline="") as h:
        h.write("".join(l + "\n" for l in lines))
    return not copies.git(at, "add", "-f", "--", PENDING).returncode and not copies.git(at, *ME, "commit", "-q", "--no-edit", "--no-verify").returncode


def _bring_in(config, space, o, at, tip):
    """1. The space's branch brought into the copy. -> the commit that would be merged."""
    s = config.spaces[space]
    here = copies.commit(at)
    if copies.git(at, "merge-base", "--is-ancestor", tip, here).returncode == 0:
        return here
    if copies.git(at, "merge-base", "--is-ancestor", here, tip).returncode == 0:
        return tip                                   # all of it is there already: nothing to merge, and nothing a suite could say of it
    got = copies.git(at, *ME, "merge", "-q", "--no-edit", "--no-ff", "--no-verify", "-m", "Merge %s into %s" % (s["branch"], o["copy"]["name"]), tip)
    if got.returncode and not _pending_too(at):
        both = copies.git(at, "diff", "--name-only", "--diff-filter=U").stdout.split()
        copies.git(at, "merge", "--abort")
        if copies.git(at, "merge-base", tip, here).returncode == 1:
            raise Back("conflict", "its branch shares no commit with %s, so git merges neither into the other: make it again from the newest %s" % (s["branch"], s["branch"]))
        if not both:
            raise WaitsAlone("git could not merge %s: %s" % (s["branch"], (got.stderr or got.stdout).strip()[-200:]))
        raise Back("conflict", "it conflicts with what %s holds now, in %s" % (s["branch"], ", ".join(both[:6]) + (
            " and %d more" % (len(both) - 6) if len(both) > 6 else "")))
    _its_submodules(space, at, s["dir"], WaitsAlone)
    return copies.commit(at)


def _its_submodules(space, at, source, waits=Waits):
    why = copies.submodules(at, source)
    if why:
        raise waits("the submodules of %s cannot be had: %s" % (space, why))


def _surroundings(config, space):
    """The process environment of a space's suite: its room's libraries as they are now."""
    import versions
    room = config.spaces[space]["room"]
    env = ((versions.read_state(config).get("now") or {}).get("rooms") or {}).get(room) if config.agents[room]["env"] == "auto" else None
    env = env or config.env_name(room)
    if env and not os.path.isdir(versions.prefix(config, env)):          # one of the owner's own, wherever conda keeps it
        import fleetagent
        env = fleetagent.conda_folders().get(env)
    if env and os.path.isdir(versions.prefix(config, env)):
        return versions.surroundings(config, env)
    return dict({k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, PYTHONNOUSERSITE="1")


def _clone(space, source, branch, there, commit=None):
    got = copies.git(source, "clone", "-q", "--shared", "--branch", branch, source, there)
    if not got.returncode and commit:
        got = copies.git(there, "checkout", "-q", "--detach", commit)
    if got.returncode:
        raise WaitsAlone("no copy of %s could be made: %s" % (space, got.stderr.strip()[-200:]))
    _its_submodules(space, there, source, WaitsAlone)


def _after_a_run(problem):
    """What a whole suite said, which it says again until something changes."""
    problem.tried = True
    return problem


def _seen(config, o, tip, confirmed):
    """All that a suite's answer stands on, as far as the kit can tell: another hour, and it asks again."""
    import versions
    return json.loads(json.dumps({"tip": tip, "commit": confirmed, "libraries": versions.read_state(config).get("now"),
                                  "minutes": config.board["merge_minutes"], "spaces": {
        n: [_env_now(s["dir"]), config.agents[s["room"]]["env"], s["test"], s["source"], s["relies_on"], None if n == o["copy"]["space"] else copies.commit(s["dir"], "refs/heads/" + s["branch"])]
        for n, s in config.spaces.items()}}))


def _env_now(folder):
    """Its settings files as they are, by size and time: what they hold is written down nowhere."""
    out = []
    for name in copies.env_files(folder):
        with contextlib.suppress(OSError):
            is_ = os.stat(os.path.join(folder, name))
            out.append([name, is_.st_size, is_.st_mtime_ns])
    return out


def _tried(config, space):
    """{order: what its suites said last, and on what}, of those that wait for it."""
    try:
        with open(_file(config, space, ".tried"), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep_tried(config, space, oid, what):
    held = {k: v for k, v in _tried(config, space).items() if what["at"] - v["at"] < 24 * RED_SECONDS}
    at = _file(config, space, ".tried")
    with open(at + ".tmp", "w", encoding="utf-8") as h:
        json.dump(dict(held, **{oid: what}), h, sort_keys=True)
    os.replace(at + ".tmp", at)


def _suites(config, space, o, at, tip):
    """3. The space's suite on what would be merged, and that of each space that relies on it. Raises Back, or Waits.
    -> {each such space: the commit its branch was at}"""
    changed = copies.git(at, "diff", "--name-only", "--no-renames", "-z", tip, "HEAD").stdout.split("\0")
    rooms = any(re.search(r"(^|/)(tests?/.*|test_[^/]*|[^/]*_test)\.py$", p) for p in changed)      # its own change of a test may be what is wrong
    import versions
    minutes, s, c = config.board["merge_minutes"], config.spaces[space], o["copy"]
    log = copies.merge_log(config, o)
    open(log, "w").close()                           # it holds the last merge tried, no more. The board is in git and never quotes it: what a program prints may be a secret

    def one(name, where, others):
        with open(log, "a", encoding="utf-8") as out:
            got = copies.tests(config, c, where, config.spaces[name]["test"], _surroundings(config, name), out, minutes=minutes, others=others, of=name)
        if got.full:
            versions.filled_up(log)
        none = copies.NONE_LOADED in (got.why or "")
        if got.unset and not got.code and not (none and rooms and name == space):
            raise _after_a_run(WaitsAlone(got.why))
        if got.code == 124:
            return "it was stopped after %d minutes (board.merge_minutes)" % minutes
        return "it failed (exit %d), as %s says" % (got.code, log) if got.code else got.why and "it does not count: " + got.why

    if not s["test"]:
        raise Waits("it has no test command (spaces.%s.test), so nothing shows a merge leaves it working: the owner writes one" % space)
    contract = "contract" in set(o.get("risk") or []) | set(o.get("raised") or [])
    for name, other in config.spaces.items():
        if contract and space in other["relies_on"] and not other["test"]:
            raise WaitsAlone("%s relies on it and has no test command (spaces.%s.test)" % (name, name))

    def branch_s(tmp):
        """The space's branch without the order, in a clone. -> (its folder, why its suite is not green, or None, or the Waits it raised)"""
        was = os.path.join(tmp, "before", space)
        _clone(space, s["dir"], s["branch"], was, tip)
        copies.bring_env(s["dir"], was, only=settings)
        copies.bring_env(s["dir"], was, ignored=True)          # and what the branch ignores and the order no more
        try:
            return was, one(space, was, ())
        except Waits as problem:
            return was, problem

    try:                                             # in the copy is nothing git does not hold (_copy_at), but the settings files of the space's own folder as they are now
        relied = {}
        settings = copies.bring_env(s["dir"], at, ignored=True)
        red, why = False, one(space, at, ())
        if why:
            with copies.scratch_folder("copy", c) as tmp:
                before = branch_s(tmp)[1]
            if isinstance(before, Waits):            # nothing it says can be told
                before = None
            if before and len({w.startswith("it does not count") for w in (before, why)}) == 1 and copies.NONE_LOADED not in why:        # no order to blame: one that puts it right is merged, as its suite is green
                if o.get("kind") != "tests":
                    raise _after_a_run(Red("the suite of %s does not pass on its branch %s without this order either: %s" % (space, s["branch"], before)))
                red = True                           # one of tests alone puts nothing right: the code order that does begins from it
            else:
                raise Back("suite", "the suite of %s, with the newest %s in it: %s" % (space, s["branch"], why))
        if contract:
            for name, other in config.spaces.items():
                if space not in other["relies_on"]:
                    continue
                with copies.scratch_folder("copy", c) as tmp:
                    there = os.path.join(tmp, "relies", name)
                    relied[name] = copies.commit(other["dir"], "refs/heads/" + other["branch"])
                    _clone(name, other["dir"], other["branch"], there, relied[name])
                    copies.bring_env(other["dir"], there)
                    why = one(name, there, [(space, at)])
                    if why:                          # its room's own, where it is red without this order too
                        copies.opened(there)
                        copies.git(there, "checkout", "-q", "-f")
                        copies.git(there, "clean", "-qffdx")
                        copies.bring_env(other["dir"], there)
                        was, own = branch_s(tmp)     # and what its own suite builds is there, as it was the first time
                        before = one(name, there, [(space, was)])
                        if before and red:           # its own branch is why, for all that can be told: as above
                            continue
                        if before:
                            raise _after_a_run(WaitsAlone("the suite of %s, which relies on it, does not pass without this order either%s: %s" % (
                                name, "" if own is None else ", and that of %s does not on its branch" % space, before)))
                if why:
                    raise Back("suite", "the suite of %s, which relies on %s: %s" % (name, space, why))
        return relied
    except versions.Waits as problem:
        raise Waits(str(problem))
    finally:                                         # what a suite writes there is nobody's work
        _no_lock(at, 0)                              # the processes of its runs are ended
        copies.opened(at)
        copies.git(at, "checkout", "-q", "-f")
        copies.git(at, "clean", "-qffd")
        _clean_submodules(at, "-qffd")


def _submodules_too(there, at):
    """The space's own folder has its submodules at what was merged, from the copy's: the next copy is made from them."""
    if not os.path.exists(os.path.join(there, ".gitmodules")):
        return
    why = copies.submodules(there, at)
    if why:                                          # merged, and not over: no copy could be made from it
        raise Waits("the submodules of %s cannot be brought to what was merged: %s" % (there, why))


def merge(config, o, now, stop=lambda: None):
    """As _merge, with the order's copy the kit's alone meanwhile."""
    with copies.used(config, o["copy"]["name"], merge=True) as mine:
        if not mine:
            raise WaitsAlone("its tests are still being run in its copy, by its room")
        return _merge(config, o, now, stop)


def _merge(config, o, now, stop):
    """Merge a confirmed order. -> (the branch's commit before, and after). Raises Back, Found or Waits; stop() raises where a halt began."""
    space = o["copy"]["space"]
    import halt
    _undo_half(config, space)
    s = _ready(config, space)
    confirmed = copies.commit(s["dir"], (o.get("report") or {}).get("commit") or "-")
    if confirmed is None:
        raise WaitsAlone("the commit %s was confirmed at is not in %s" % (o["id"], space))
    branch = "refs/heads/" + s["branch"]
    for _ in range(MOST_LOOKS):
        tip = copies.commit(s["dir"], branch)
        lost = copies.no_submodule(s["dir"], tip, confirmed)
        if lost:                                     # git would check none of its submodules out
            raise Back("submodule", lost)
        at = _copy_at(config, o, confirmed)
        result = _bring_in(config, space, o, at, tip)
        import pushing
        # as the push will ask, where there is one: what only git holds here is no secret told yet
        found = scan(config, space, at, tip, result, pushed=pushing.pushed(config, space) if config.spaces[space]["remote"] else None)
        if found:
            raise Found(found)
        relied = {}
        if result != tip:
            _in_the_way(s["dir"], tip, result)
            seen = _seen(config, o, tip, confirmed)
            had = _tried(config, space).get(o["id"]) or {}
            if had.get("seen") == seen and halt.elapsed(config, had["at"], now) < RED_SECONDS:
                raise {"Red": Red, "WaitsAlone": WaitsAlone}.get(had["kind"], Waits)(had["why"])
            began = time.monotonic()
            try:
                relied = _suites(config, space, o, at, tip)
            except Back as problem:
                problem.result = result
                raise
            except Waits as problem:
                if getattr(problem, "tried", False):
                    _keep_tried(config, space, o["id"], {"seen": seen, "at": now + time.monotonic() - began, "kind": type(problem).__name__, "why": str(problem)})
                raise
        stop()
        theirs = {name: copies.commit(config.spaces[name]["dir"], "refs/heads/" + config.spaces[name]["branch"]) for name in relied}
        if copies.commit(s["dir"], branch) != tip or theirs != relied:           # a space that relies on it merged one of its own meanwhile
            continue
        _ready(config, space)
        write_state(config, space, {"order": o["id"], "before": tip, "result": result, "at": now})
        if result != tip:
            got = copies.git(s["dir"], "merge", "-q", "--ff-only", "--no-verify", "--no-overwrite-ignore", result)
            if copies.commit(s["dir"], branch) != result:
                raise WaitsAlone("%s could not be moved on to %s: %s" % (s["branch"], result[:12], (got.stderr or got.stdout).strip()[-200:]))
            _submodules_too(s["dir"], at)
        return tip, result
    raise Waits("its branch %s, or that of a space that relies on it, moved %d times while its suite ran" % (s["branch"], MOST_LOOKS))


# ---------------------------------------------------------------- what becomes of the order

def _was_moved(config, space, state, o):
    """Whether the branch holds the result a stopped process had written down before it moved it."""
    s = config.spaces[space]
    moved = bool(state.get("result")) and copies.git(s["dir"], "merge-base", "--is-ancestor", state["result"], "refs/heads/" + s["branch"]).returncode == 0
    if moved:                                        # it may have stopped before this: the copy, where they are, goes next
        _submodules_too(s["dir"], copies.path(config, o))
    return moved


def _in_the_way(folder, tip, result):
    """A file nobody committed in the space's own folder where the result adds one: git would refuse to write over it, once the suite has run,
    and writes over one it ignores with no word."""
    new = [p for p in copies.git(folder, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", tip, result).stdout.split("\0") if p]
    above = {p[:m.start()] for p in new for m in re.finditer("/", p)}                 # nor a file where it adds a folder
    new += sorted(p for p in above if os.path.lexists(os.path.join(folder, p)) and (os.path.islink(os.path.join(folder, p)) or not os.path.isdir(os.path.join(folder, p))))
    for n in range(0, len(new), 500):
        got = copies.git(folder, "--literal-pathspecs", "ls-files", "--others", "-z", "--", *new[n:n + 500]).stdout
        if got:
            raise WaitsAlone("%s holds %s, which nobody committed, where the order adds a file of that name: move it away" % (folder, got.split("\0")[0]))


def _tables(config, o):
    """What `factory table install` put in a copy stands in the space now that it is merged: the kit's record says so too."""
    import factorytable
    import generated_record
    space, at = o["copy"]["space"], copies.path(config, o)
    there = os.path.realpath(config.spaces[space]["dir"])
    with contextlib.suppress(generated_record.Unreadable):           # the owner's to repair: `factory check` says so
        rows = generated_record.current(config)
        for row in rows.values():
            if not row["path"].startswith(os.path.realpath(at) + os.sep):
                continue
            path = os.path.join(there, os.path.relpath(row["path"], os.path.realpath(at)))
            try:
                holds = factorytable.read_file(path)[0]["source_digest"]
            except factorytable.Bad:
                continue
            if holds == row["source_digest"] != (rows.get(path) or {}).get("source_digest"):          # its room may have taken the install back
                generated_record.append(config, dict(row, repository=there, path=path))


def _done(config, o, before, after, now):
    import board
    import halt
    space = o["copy"]["space"]
    _tables(config, o)
    if before != after:
        _say_merged(config, {"t": now, "order": o["id"], "space": space, "repo": config.spaces[space]["dir"], "before": before, "after": after,
                             "confirmed": o.get("since"), "back": (o.get("merge") or {}).get("back") or 0, "ruled": True})

    def apply(rec, x):
        board._move(x, "done", "merge", now)
        x["merge"] = dict({k: v for k, v in (x.get("merge") or {}).items() if k != "red"}, before=before, commit=after, at=now)
    board._order_change(config.vault_dir, o["id"], "kit", now, "merge", apply)
    _figure(config, now, "merged", space, order=o["id"], took=halt.elapsed(config, o.get("since") or now, now), back=(o.get("merge") or {}).get("back") or 0)
    copies.take_away(config, o)
    with contextlib.suppress(OSError):
        os.remove(copies.merge_log(config, o))


def _is_red(rec, x):
    if x.get("status") == "confirmed":               # it takes no place meanwhile (places.clash): the one that puts the branch right may be picked
        x["merge"] = dict(x.get("merge") or {}, red=True)


def _printable(text):
    """What is typed into a session: a file's name may hold any key."""
    return "".join(c if c.isprintable() else "?" for c in text)


def _on_its_branch(config, o):
    """The copy is its room's again: on the order's branch, its submodules where that has them, and with the space's settings files."""
    at = copies.path(config, o)
    copies.git(at, "checkout", "-q", "-f", o["copy"]["name"])
    copies.submodules(at, config.spaces[o["copy"]["space"]]["dir"])
    copies.bring_env(config.spaces[o["copy"]["space"]]["dir"], at, ignored=True)


def _figure(config, now, what, space, **more):
    """A line of what Efficiency shows by space (monitor/collector/merge_figures.py): an order merged, sent back or stuck, and when the space
    came to hold as many orders as it takes, and no longer did."""
    with contextlib.suppress(OSError):
        os.makedirs(folder(config), exist_ok=True)
        with open(os.path.join(folder(config), "figures.jsonl"), "a", encoding="utf-8") as h:
            h.write(json.dumps(dict(more, t=now, what=what, space=space), sort_keys=True) + "\n")


def _back(config, o, problem, now):
    """The order goes back to its room, first on its list, or is stuck. -> what became of it."""
    import board
    most, at = config.board["merges_before_stuck"], copies.path(config, o)
    result, name = getattr(problem, "result", None), o["copy"]["name"]
    confirmed = copies.commit(at, o["report"]["commit"])
    if result and result != confirmed and copies.commit(at, "refs/heads/" + name) == confirmed:
        copies.git(at, "branch", "-q", "-f", name, result)       # the room goes on from the merge, which was clean
    _on_its_branch(config, o)
    out, why = {}, _printable(" / ".join(str(problem).splitlines()))

    def apply(rec, x):
        m = x.get("merge") or {}
        n = (m.get("back") or 0) + 1
        x["merge"] = {"back": n, "kind": problem.kind, "why": why, "at": now, "confirmed": confirmed, "from": m.get("from") or 0,
                      **({"result": result} if result and result != confirmed else {})}
        times = n - (m.get("from") or 0)       # since the owner last freed it
        if times >= most:
            board._move(x, "stuck", "merge", now)
            x["stuck"], x["stuck_by"] = "came back from its merge %d times; the last: %s" % (times, why), "merge"
        else:
            board._move(x, "open", "merge", now)
        out["said"] = "stuck" if x["status"] == "stuck" else "sent back"
    board._order_change(config.vault_dir, o["id"], "kit", now, "merge back", apply)
    _figure(config, now, "back", o["copy"]["space"], order=o["id"], kind=problem.kind, stuck=out["said"] == "stuck")
    return "%s: %s" % (out["said"], why)


def _found(config, o, found, now):
    """What the scan found stops the order: its place and its kind, to the vault and the owner."""
    import board
    found = [(_printable(place), kind) for place, kind in found]
    what = "; ".join("%s: %s" % f for f in found[:10]) + (" and %d more" % (len(found) - 10) if len(found) > 10 else "")

    def apply(rec, x):
        board._move(x, "stuck", "merge", now)
        x["stuck"], x["stuck_by"] = "not merged: the scan found what must not enter git: " + what, "scan"
        x["merge"] = dict({k: v for k, v in (x.get("merge") or {}).items() if k != "red"}, kind="scan", why=what, at=now, confirmed=x["report"]["commit"],
                          untold=["- %s: %s" % f for f in found[:50]] + (["- and %d more" % (len(found) - 50)] if len(found) > 50 else []))
    _on_its_branch(config, o)                        # first, as _back does: a copy on no branch is no copy to go on in
    board._order_change(config.vault_dir, o["id"], "kit", now, "merge back", apply)
    _figure(config, now, "back", o["copy"]["space"], order=o["id"], kind="scan", stuck=True)
    tell_found(config, now)
    return "stuck: " + what


def _is_told(rec, x):
    x["merge"].pop("untold", None)


def tell_found(config, now):
    """The vault's letter of what a scan found, for each order it has had none of: one that could not be written is written at a later pass."""
    import board
    import fleetagent
    import floor
    sent = []
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "letters"), "a") as h:
        fcntl.flock(h, fcntl.LOCK_EX)                      # the watcher and each space's merges are at it: one of them sends it
        for o in list(board.load(config.vault_dir).orders.values()):
            lines = (o.get("merge") or {}).get("untold")
            if not lines or o.get("status") != "stuck":
                continue
            with contextlib.suppress(Exception):
                sent.append(floor.send(config, config.vault_stem, "scan-found.md", "scan-found", o.get("task"), o["id"],
                                       {"vault": config.vault_stem, "space": o["copy"]["space"], "found": "\n".join(lines)}, poke=lambda to, line: None))
                board._order_change(config.vault_dir, o["id"], "kit", now, "told", _is_told)
    for path in sent:
        with contextlib.suppress(Exception):
            fleetagent.poke(config, config.vault_stem, None, path)


class Halted(Exception):
    pass


def _housekeeping(config, space, state, clock, stop, alone=None):
    """Merge what a room's housekeeping committed in its copy (bin/housekeep.py), as an order is. Nobody has ruled on it, so the inspector gets
    a merge order for it. One that does not go in is left on its branch, and Health says why. -> (its branch, what became of it), or None."""
    import housekeep
    for repo, run in housekeep.to_merge(config, space):
        o, why = housekeep.as_order(run), None
        try:
            if state.get("order") == o["id"] and _was_moved(config, space, state, o):
                before, after = state["before"], state["result"]
            else:
                with same_versions(config):
                    before, after = merge(config, o, clock(), stop)
            _tables(config, o)
            _say_merged(config, {"t": clock(), "order": o["id"], "space": space, "repo": repo, "before": before, "after": after, "ruled": False})
            _record(config, repo, after)
        except Halted:
            return None
        except (Back, Found) as problem:
            why = "; ".join("%s: %s" % f for f in problem.args[0]) if isinstance(problem, Found) else str(problem)
        except Exception as problem:
            return _wait(config, space, o["id"], problem, clock(), alone)
        try:
            housekeep.merged(config, repo, clock(), why)
        except Exception as problem:
            return _wait(config, space, o["id"], problem, clock(), alone)
        write_state(config, space, {})
        return o["id"], "not merged: " + why if why else "merged"
    return None


def _why(problem):
    return str(problem) if isinstance(problem, (Waits, copies.Refused)) else "%s: %s" % (type(problem).__name__, problem)


def _record(config, repo, commit):
    """What the merge trigger writes of a commit nobody ruled on (hooks/merge_trigger/hook.sh.in): the inspector's merge order comes of it."""
    import fleetkit
    import theloop
    at = os.path.join(theloop.merges_dir(config), fleetkit.record_name(repo))
    os.makedirs(os.path.dirname(at), exist_ok=True)
    with open(at + ".tmp", "w", encoding="utf-8") as h:
        h.write("%s %s\n" % (commit, repo))
    os.replace(at + ".tmp", at)


def _wait(config, space, oid, problem, now, alone=None):
    """What stopped the merges of a space, for Health; alone: {order: the problem} of those that waited on their own account before it."""
    if alone:
        _wait(config, space, oid, problem, now)
        also = [{"order": x, "why": _why(p)} for x, p in alone.items() if x != oid]
        state = read_state(config, space)
        write_state(config, space, dict(state, waits=dict(state["waits"], also=also)))
        return oid, "waits: " + _why(problem)
    why = _why(problem)
    write_state(config, space, dict({k: v for k, v in read_state(config, space).items() if k != "waits"}, waits={"order": oid, "why": why, "at": now}))
    return oid, "waits: " + why


def work(config, space, now=None):
    """Merge what waits in a space, one order after another. -> [(order, what became of it)]; nothing when another process is at it."""
    import board
    import halt
    import housekeep
    clock = time.time if now is None else lambda: now
    out, alone = [], {}

    def stop():
        if halt.door(config):
            raise Halted()
    with only_one(config, space) as mine:
        if not mine:
            return out
        while True:
            rec, state = board.load(config.vault_dir), read_state(config, space)
            o = rec.orders.get(state.get("order") or "")
            try:
                moved = o is not None and o.get("status") == "confirmed" and _was_moved(config, space, state, o)
                if moved:                            # and the kit stopped before it said so
                    _done(config, o, state["before"], state["result"], clock())
            except Exception as problem:
                return out + [_wait(config, space, o["id"], problem, clock(), alone)]
            if moved:
                write_state(config, space, {})
                out.append((o["id"], "merged"))
                continue
            todo = [o for o in waiting(rec, space) if o["id"] not in alone]
            if not todo and not halt.door(config):
                tidied = _housekeeping(config, space, state, clock, stop, alone)
                if tidied:
                    out.append(tidied)
                    if tidied[1].startswith("waits: "):
                        return out
                    continue
            if not todo or halt.door(config):
                if not todo and state and not halt.door(config) and not housekeep.to_merge(config, space):
                    write_state(config, space, {})
                if alone:
                    _wait(config, space, *list(alone.items())[0], clock(), alone)
                return out + [(oid, "waits: " + _why(problem)) for oid, problem in alone.items()]
            o = todo[0]
            try:
                try:
                    with same_versions(config):
                        before, after = merge(config, o, clock(), stop)
                    _done(config, o, before, after, clock())
                    said = "merged"
                except Halted:
                    return out
                except Found as problem:
                    said = _found(config, o, problem.args[0], clock())
                except Back as problem:
                    said = _back(config, o, problem, clock())
                except WaitsAlone as problem:
                    alone[o["id"]] = problem
                    if isinstance(problem, Red) and not (o.get("merge") or {}).get("red"):
                        board._order_change(config.vault_dir, o["id"], "kit", clock(), "merge waits", _is_red)
                    continue
            except Exception as problem:                       # Waits, or what nobody expected, the board not written too: told, and tried again
                return out + [_wait(config, space, o["id"], problem, clock(), alone)]
            write_state(config, space, {})
            out.append((o["id"], said))


# ---------------------------------------------------------------- the watcher's

RUNNING = []


def start_work(config, space):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    os.makedirs(folder(config), exist_ok=True)
    with open(_file(config, space, ".log"), "a", encoding="utf-8") as log:
        RUNNING.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), "work", space], stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True, env=dict(env, FACTORY_TOML=config.path)))


def _takes_one(rec, x):
    """Copies are switched off while this one is in its copy: its space takes one order at a time from now on, as copies.for_pick refuses more."""
    if x.get("copy"):
        x["copy"] = dict(x["copy"], at_once=1)


def _full(config, rec, now):
    """Write down each space that holds as many orders, from pick to merge, as it takes, when it comes to and when it no longer does: as
    many as places.clash goes by, the least that one of them says."""
    held, red = {}, {}
    for o in rec.orders.values():
        if o.get("copy") and o.get("status") in ("picked", "reported", "confirmed"):
            held.setdefault(o["copy"]["space"], []).append(o["copy"].get("at_once") or 1)
            red[o["copy"]["space"]] = red.get(o["copy"]["space"], 0) + (o["status"] == "confirmed" and bool((o.get("merge") or {}).get("red")))
    full = sorted(n for n, most in held.items() if n in config.spaces and len(most) - red[n] + min(red[n], min(most) - 1) >= min(most))
    at = os.path.join(folder(config), "spaces.full")          # a name no space's own state can have
    was = []
    with contextlib.suppress(OSError, ValueError), open(at, encoding="utf-8") as h:
        was = json.load(h)
    if full != was:
        for n in sorted(set(full) ^ set(was)):
            _figure(config, now, "full", n, on=n in full)
        os.makedirs(folder(config), exist_ok=True)
        with open(at + ".tmp", "w", encoding="utf-8") as h:
            json.dump(full, h)
        os.replace(at + ".tmp", at)


def merging_pass(config, now, start=start_work):
    """The watcher's: each space with a confirmed order has it merged, by a process of its own; the copies of orders that are over go.
    -> [(name, what)]"""
    import board
    import floor
    import halt
    import housekeep
    import repair
    import restarts
    out = []
    RUNNING[:] = [p for p in RUNNING if p.poll() is None]
    if not board.exists(config.vault_dir):
        return out
    rec = board.load(config.vault_dir)
    if any(copies.on(config, space) for space in config.spaces):
        os.makedirs(copies.top(config), exist_ok=True)            # there when a session starts: its settings name it
    for o in rec.orders.values():
        c = o.get("copy") or {}
        if o.get("status") in ("picked", "reported", "confirmed") and c.get("at_once", 1) != 1 and c.get("space") in config.spaces and not copies.on(config, c["space"]):
            board._order_change(config.vault_dir, o["id"], "kit", now, "copies off", _takes_one)
        if o.get("status") == "confirmed" and (o.get("copy") or {}).get("space", next(iter(config.spaces), None)) not in config.spaces:
            floor.find(config, "merging", "%s waits to be merged into %s, which is no space of factory.toml now: put its entry back" % (
                o["id"], o["copy"]["space"]), now, cause={"kind": "merging", "space": o["copy"]["space"], "order": o["id"]})
    housekeep.tell_not_merged(config, now)
    if any((o.get("merge") or {}).get("untold") for o in rec.orders.values()):
        tell_found(config, now)
    for repo, run in housekeep.last_runs(config).items():
        if run.get("outcome") == "merging" and run.get("space") not in config.spaces:
            floor.find(config, "merging", "what housekeeping committed in %s (%s) waits to be merged into %s, which is no space of factory.toml now: put its entry back" % (
                repo, run["branch"], run["space"]), now, cause={"kind": "merging", "space": run["space"], "order": run["branch"]})
    _full(config, rec, now)
    restarts.tell_not_read(config, now)
    for space in config.spaces:
        todo, stopped = waiting(rec, space), read_state(config, space).get("waits") or {}
        todo = todo or [housekeep.as_order(run) for _, run in housekeep.to_merge(config, space)]
        if not todo:
            if stopped:                              # over, though its last step failed: nothing waits
                with only_one(config, space) as mine:
                    if mine:
                        write_state(config, space, {k: v for k, v in read_state(config, space).items() if k != "waits"})
            continue
        if stopped:
            for w in [stopped] + (stopped.get("also") or []):
                floor.find(config, "merging", "%s waits to be merged into %s: %s" % (w["order"], space, w["why"]), now,
                           cause={"kind": "merging", "space": space, "order": w["order"]})
            if halt.elapsed(config, stopped["at"], now) < RETRY_SECONDS:
                continue
        with only_one(config, space) as mine:
            pass
        if mine and not repair.not_whole(config):
            start(config, space)
            out.append((todo[0]["id"], "its merge is begun"))
    return out + copies.tidy(config, rec)


def main(argv):
    import fleetlib
    if len(argv) != 2 or argv[0] != "work":
        print("usage: merging.py work <space>: the watcher begins it", file=sys.stderr)
        return 2
    import versions
    why = versions.in_a_session()
    if why:
        print("merging.py: refused: a merge is the kit's to make: %s" % why, file=sys.stderr)
        return 2
    config = fleetlib.config()
    import restarts
    why = restarts.read_whole(config, "merging", BEGAN)
    if why:
        print("merging.py: not begun: %s; the watcher begins it again" % why, flush=True)
        return 0
    with copies.cleaned_up():
        for oid, what in work(config, argv[1]):
            print("%s: %s" % (oid, what), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
