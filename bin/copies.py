"""copies.py -- v2.0.0 (part 3, K1): each order works in a copy of its space of its own, a git work tree the kit makes at the pick.

The copy of p3-t212-wo27-keep-old-store in the space store is <layout.copies_dir>/store/p3-t212-wo27-keep-old-store, on a branch of that
name begun from the space's branch. The order's subagents work there; the space's own folder is written only by the kit, which brings
the order's work into it once it is confirmed (bin/merging.py). The write fence holds both. board.own_copies, or own_copies of one
space, set to false: an order works in the space's folder, one at a time, as before.

On the board the order carries `copy`: {"space", "name" (the folder's and the branch's), "base" (the commit it began from), "slot" (its
block of ports), "at_once" (spaces.<name>.orders_at_once at its pick), "made"}. Everything that treats such an order in another way
goes by that field, so an order picked before this release ends as it began.

`factory copy test <order> [arguments]` runs the space's tests there. What a run counts for is proved, never supposed: with an environment
a room shares, `import` may find an installed older version of the space, or another copy. So the copy's own modules come first on the
path, and a witness (witness/sitecustomize.py) writes down where each of them was loaded from. A run with one from anywhere else, or with
none at all, does not count. Two runs meet nowhere: each has a scratch folder, a block of ports and a name for its containers of its own.
Standard library only.
"""
import contextlib
import fcntl
import fnmatch
import glob
import hashlib
import os
import re
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import names as naming  # noqa: E402
import order_copies  # noqa: E402

LIVE = ("held", "open", "picked", "reported", "confirmed", "stuck")       # an order that is not over may need its copy
FIRST_PORT, PORTS = 21000, 20             # an order's block: FIRST_PORT + its slot * PORTS, and the PORTS after it
NONE_LOADED = "it loaded none of "
PORTS_FOLDER = "/tmp/code-factory-ports-%d"          # one for the machine, whatever a factory's TMPDIR
BLOCKS = 2000                             # as many as there are ports for
TIDYING = 500                             # the housekeeping's blocks of ports begin with this one
KEEP_PINS = 7 * 86400
ME = ("-c", "user.name=factory", "-c", "user.email=factory@localhost", "-c", "commit.gpgsign=false")
WITNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "witness")
PLUGIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testing")        # `-p factory_req` finds the kit's plugin there
NO_MODULE = ("setup.py", "conftest.py", "noxfile.py", "fabfile.py", "tasks.py", "manage.py")       # a tool's file at the top, imported by none


class Refused(Exception):
    pass


# ---------------------------------------------------------------- where a copy is

on, top = order_copies.on, order_copies.top              # as the write fence reads them: hooks/order_copies.py


def path(config, o):
    """The folder of an order's copy, or None: it has none."""
    c = o.get("copy")
    return os.path.join(top(config), c["space"], c["name"]) if c else None


def where(config, o, otherwise=None):
    """The folder an order's work is in: its copy, else its space's own."""
    return path(config, o) or otherwise


# the settings git itself writes into a repository, none of which names a program
PLAIN = {"core": ("repositoryformatversion", "filemode", "bare", "logallrefupdates", "hookspath", "ignorecase", "precomposeunicode", "symlinks"),
         "remote": ("url", "fetch"), "branch": ("remote", "merge", "rebase"), "user": ("name", "email")}
REPOSITORY = b"\0\0\xe0\0"          # the mode git's index gives an entry that is a repository (where it is some other figure, only a moment is lost)


def _plain(folder):
    """Whether a repository's own settings are all plain ones. One that holds another, with settings of its own (a submodule, or a folder with a
    .git that was added), or that cannot be read, is not."""
    try:
        at = os.path.join(folder, ".git")
        own = at
        if not os.path.isdir(at):                      # a work tree's: "gitdir: <the repository's>/worktrees/<its name>"
            with open(at, encoding="utf-8") as h:
                own = at = os.path.join(folder, h.read().partition("gitdir: ")[2].strip())
            with open(os.path.join(at, "commondir"), encoding="utf-8") as h:
                at = os.path.join(at, h.read().strip())
        if os.path.lexists(os.path.join(at, "modules")):
            return False
        if any(f.startswith("sharedindex.") for f in os.listdir(own)):
            return False
        with contextlib.suppress(FileNotFoundError), open(os.path.join(own, "index"), "rb") as h:
            if REPOSITORY in h.read():
                return False
        section = None
        with open(os.path.join(at, "config"), encoding="utf-8") as h:
            for line in h:
                head = re.fullmatch(r'\s*\[(\w+)(?: "[^"\\\]]*")?\]\s*', line)
                key = re.match(r"\s*([A-Za-z]+)\s*=[^\\]*$", line)
                if head:
                    section = head.group(1).lower()
                elif line.strip() and not (key and key.group(1).lower() in PLAIN.get(section, ())):
                    return False
        return True
    except (OSError, ValueError):
        return False


# what the user's own settings of git may say otherwise, and the kit goes by
OWN = ("-c", "status.showUntrackedFiles=normal", "-c", "merge.verifySignatures=false", "-c", "submodule.recurse=false",
       "-c", "log.showRoot=true", "-c", "core.sparseCheckout=false")


def dirty(folder, *more):
    """What a work tree holds that nobody committed, as git status says it; its own words where it cannot, so that no such tree passes for clean."""
    got = git(folder, "status", "--porcelain", *more)
    if not more and not got.returncode and not got.stdout.strip() and os.path.exists(os.path.join(folder, ".gitmodules")):
        got = git(folder, "status", "--porcelain", "--ignore-submodules=none")        # work in a submodule, or another commit of it, whatever .gitmodules has git ignore
    return got.stdout.strip() or (got.returncode and "git status fails there: %s" % (" ".join(got.stderr.split())[-200:] or "exit %d" % got.returncode)) or ""


def unhide(folder):
    """A file marked so that git says nothing of what is changed in it (update-index --skip-worktree, --assume-unchanged) is marked no more: a copy
    is what git says it is, and each submodule in it."""
    for at in [folder] + list(submodule_folders(folder)):
        marked = [line[2:] for line in git(at, "ls-files", "-vz").stdout.split("\0") if line[:1] == "S" or line[:1].islower()]
        for n in range(0, len(marked), 500):
            for flag in ("--no-skip-worktree", "--no-assume-unchanged"):
                git(at, "update-index", flag, "--", *marked[n:n + 500])


def opened(folder):
    """The read-only folders a suite left there (a module cache, a built environment) may be written again: neither git nor Python removes
    what lies in one. It follows no link."""
    for at, dirs, _files in os.walk(folder):
        for name in [at] + [os.path.join(at, d) for d in dirs]:       # before the walk looks into them
            with contextlib.suppress(OSError):
                mode = os.lstat(name).st_mode
                if stat.S_ISDIR(mode) and mode & 0o700 != 0o700:
                    os.chmod(name, stat.S_IMODE(mode) | 0o700)


def clear(folder):
    opened(folder)
    shutil.rmtree(folder, ignore_errors=True)


def git(folder, *args, **more):
    """Git in a folder, the factory's hooks and the user's own settings of hooks aside: what the kit does is no agent's commit. A repository's
    settings can name programs of their own (a filter, a file monitor, what fetches an object it lacks), and what runs in a copy can write them:
    with any but the plain ones in them it runs as a space's own code does, with nobody's rights in the factory."""
    return raw(folder, *args, text=True, errors="replace", **more)


def raw(folder, *args, **more):
    """The same, and what it says as bytes. It reads each object and each commit's parents as they are, as what sends them does: anything that
    runs in a copy could write a replacement, or a graft, that shows it another."""
    more["env"] = dict(more.get("env") or os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE="/dev/no-grafts")
    first = [] if _plain(folder) else [sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "spacecode.py")]
    if "input" not in more:
        more["stdin"] = subprocess.DEVNULL
    return subprocess.run(first + ["git", *OWN, "-C", folder, "-c", "core.hooksPath=/dev/null", *args], capture_output=True, **more)


def commit(folder, name="HEAD"):
    got = git(folder, "rev-parse", "--verify", "--quiet", name + "^{commit}")
    return got.stdout.strip() if got.returncode == 0 else None


def _of(folder, repo):
    """Whether a folder is a sound work tree of that repository."""
    if not os.path.isfile(os.path.join(folder, ".git")):
        return False
    got = git(folder, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir")
    return got.returncode == 0 and [os.path.realpath(p) for p in got.stdout.split("\n")[:2]] == [
        os.path.realpath(folder), os.path.realpath(os.path.join(repo, ".git"))]


@contextlib.contextmanager
def lock(config):
    """One work tree made or taken away at a time."""
    folder = os.path.join(config.at_root(config.layout["tools_dir"]), "copies")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "lock"), "a") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        yield


@contextlib.contextmanager
def used(config, name, merge=False):
    """A copy's folder is in use: any number of runs of its tests at once, or its merge, alone. Yields whether it is ours."""
    folder = os.path.join(config.at_root(config.layout["tools_dir"]), "copies")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + ".lock"), "a") as h:
        try:
            fcntl.flock(h, (fcntl.LOCK_EX if merge else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


# ---------------------------------------------------------------- made, taken up again, and taken away

def moved_on(where, before, after):
    """[(path, the commit before or None, the commit after)] of each submodule that is at another commit after than before."""
    got, out = git(where, "diff", "--raw", "--ignore-submodules=none", "--no-renames", "--no-abbrev", "-z", before, after), []
    if got.returncode:
        raise Refused("git cannot say which submodules moved on: %s" % got.stderr.strip()[-200:])
    words = got.stdout.split("\0")
    for n in range(0, len(words) - 1, 2):
        modes = words[n].lstrip(":").split(" ")
        if modes[1] == "160000":
            out.append((words[n + 1], modes[2] if modes[0] == "160000" else None, modes[3]))
    return out


def no_submodule(at, branch, after):
    """What is wrong with a repository committed inside this one that .gitmodules does not name, or None: git keeps a number of it and no more.
    Of what `after` has since it left the branch: what the branch did since, or had then, is no order's."""
    before = git(at, "merge-base", branch, after).stdout.strip()
    if not before:
        return None
    named = _paths(git(at, "config", "--blob", after + ":.gitmodules", *NAMED).stdout)
    for path, _, _ in moved_on(at, before, after):
        if path not in named:
            return "%s is committed as a repository of its own, which .gitmodules does not name, so nobody else gets what is in it: take it out " \
                "(`git rm --cached %s`), or make it a submodule" % (path, shlex.quote(path))


NAMED = ("-z", "--get-regexp", r"^submodule\..*\.path$")


def _paths(said):
    """{path: the start of its settings' keys} of what git config says to NAMED."""
    return {path: key[:-len("path")] for key, _, path in (one.partition("\n") for one in said.split("\0") if one)}


def _named(at):
    """{path: the start of its settings' keys} of what .gitmodules names. Read as a file: no repository's settings are asked."""
    file = os.path.realpath(os.path.join(at, ".gitmodules"))
    if not os.path.isfile(file):
        return {}
    return _paths(subprocess.run(["git", "config", "--file", file, *NAMED], cwd="/", stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                 errors="surrogateescape").stdout)


def held_as_repositories(at):
    """{path: the commit it is to be at} of what a work tree's index holds as a repository, a submodule or not."""
    return dict(reversed(line.split()[1:2] + [line.split("\t", 1)[1]]) for line in git(at, "ls-files", "-sz").stdout.split("\0") if line.startswith("160000 "))


def _submodules_of(at):
    """[(path, the start of its settings' keys, the commit it is to be at)] of the submodules of a work tree: what is committed as a repository
    at a path .gitmodules names."""
    named = _named(at)
    if not named:
        return []
    held = held_as_repositories(at)
    return [(path, key, held[path]) for path, key in named.items() if path in held]


def submodule_paths(at):
    """The submodules checked out in a work tree, by their paths in it."""
    return [path for path, _, _ in _submodules_of(at) if os.path.exists(os.path.join(at, path, ".git"))]


def submodule_folders(at):
    """The folders of the submodules checked out in a work tree, and of theirs."""
    for path in submodule_paths(at):
        yield os.path.join(at, path)
        yield from submodule_folders(os.path.join(at, path))


def submodules(at, *sources):
    """The submodules of a work tree, and theirs, as its commit has them, from the first of these folders that holds the commit, so that no network is asked. One
    after another: git does none where a repository is committed that .gitmodules does not name, though somebody else's library may well hold one. The
    addresses are given to the one command: the settings are the space's own, shared by each of its copies. -> what git said against it, or None"""
    for path, key, asked in _submodules_of(at):
        lib = os.path.join(at, path)
        if not os.path.exists(os.path.join(lib, ".git")) or commit(lib) != asked:
            have = [f for f in (os.path.join(s, path) for s in sources) if os.path.exists(os.path.join(f, ".git"))]
            have = [f for f in have if commit(f, asked)] or have
            if have and os.path.exists(os.path.join(lib, ".git")) and commit(lib, asked) is None:        # one that stands asks its own remote alone
                git(lib, "-c", "protocol.file.allow=always", "fetch", "-q", have[0], asked)
            url = ["-c", "%surl=%s" % (key, have[0])] if have else []
            got = git(at, "-c", "protocol.file.allow=always", *url, "submodule", "update", "-q", "--init", "--checkout", "--", path)          # whatever .gitmodules has it do
            if got.returncode or commit(lib) != asked:
                return (got.stderr or got.stdout).strip()[-300:] or "git submodule update left %s at another commit" % path
        if os.path.exists(os.path.join(lib, ".git")):
            why = submodules(lib, *(os.path.join(s, path) for s in sources))
            if why:
                return why
    return None


def _slot(rec):
    taken = {(o.get("copy") or {}).get("slot") for o in rec.orders.values() if o.get("status") in LIVE}
    return next(n for n in range(len(taken) + 1) if n not in taken)


def picked(rec, o, c):
    """The copy as an order's pick writes it down: a new one's block of ports is taken here, under the board's lock, so no two have one."""
    return c if o.get("copy") else dict(c, slot=_slot(rec))


def tidying_slot(config, space):
    """The block of ports of a space's housekeeping, which is no order's."""
    return TIDYING + sorted(config.spaces).index(space)


def for_pick(config, rec, oid, now):
    """The copy an order works in, made at its pick, or the one it has. -> (what the board keeps as `copy`, or None: it works in the
    space's own folder; what to say of it, or None)."""
    o = rec.orders.get(oid) or {}
    import places
    name = places.repo_of(rec, o)
    if name is None and o.get("task") in rec.tasks and o.get("status") == "open" and places.is_work(o):         # written before an owner's chore named one
        import board
        mine = [n for n, s in config.spaces.items() if s["room"] == o.get("agent")]
        if len(mine) == 1 or not o.get("picked_at") and any(on(config, n) for n in mine):        # one begun before copies were on ends where it is
            name = board.chore_space(config, rec, o["task"], o.get("agent"))
    beside = next((x["id"] for x in rec.orders.values() if x["id"] != oid and x.get("status") in ("picked", "reported", "confirmed")
                   and (x.get("copy") or {}).get("space") == name and not (x.get("merge") or {}).get("red")), None) if name in config.spaces and not on(config, name) else None
    if beside and o.get("status") == "open" and places.is_work(o) and not o.get("copy"):
        raise Refused("%s takes one order at a time in its own folder (own_copies is off), and %s is in a copy of it until it is merged" % (name, beside))
    if o.get("status") != "open" or not places.is_work(o) or (config.spaces.get(name) is None) or not on(config, name) and not o.get("copy"):
        return o.get("copy"), None                # the board refuses what it refuses, in its own words
    if not o.get("copy") and o.get("picked_at"):  # begun before copies were on: it ends where it began
        return None, None
    c = o.get("copy")
    s = config.spaces[c["space"] if c else name]
    with lock(config):
        base = commit(s["dir"], "refs/heads/" + s["branch"])
        if base is None:
            raise Refused("%s has no commit on its branch %s, so no copy of it can be made: it needs a first one (`factory repo-new` "
                          "makes one), or its `branch` in factory.toml is wrong" % (name, s["branch"]))
        said = None
        if c is None:
            c = {"space": name, "name": oid, "base": base, "slot": _slot(rec), "at_once": s["orders_at_once"], "made": int(now)}
        folder = path(config, {"copy": c})
        if not o.get("copy"):                     # a pick stopped half way left what stands there: it is made again
            branch = "refs/heads/" + c["name"]
            if os.path.lexists(folder):
                set_aside(folder, now)
                git(s["dir"], "worktree", "prune")
            if git(s["dir"], "merge-base", "--is-ancestor", branch, base).returncode == 0:
                git(s["dir"], "branch", "-q", "-D", c["name"])
            elif commit(s["dir"], branch):        # with work on it, whoever's: it goes on from there
                c["base"] = git(s["dir"], "merge-base", branch, base).stdout.strip() or base
        if os.path.lexists(folder) and not _of(folder, s["dir"]):
            said = "its copy was no sound work tree any more and is set aside, at %s" % set_aside(folder, now)
        if os.path.lexists(folder):
            left = dirty(folder)
            moved = git(folder, "merge-base", "--is-ancestor", base, "refs/heads/" + c["name"]).returncode == 1
            return c, "; ".join(filter(None, [
                "its copy was kept, with work in it that is not committed (git status there)" if left else None,
                "%s has moved on since: where the order needs what is new there, `git merge %s` in its copy%s" % (
                    s["branch"], s["branch"], ", once its work is committed" if left else "") if moved else None])) or None
        if o.get("copy") and said is None:
            said = "its copy was missing, and is made again from its branch"
        _add(s, folder, c)
        return c, said


def _all_there(at, tests):
    """Whether each of these tests, one at least, is named in what the copy's commit holds: its order had nothing to write."""
    def there(test):
        n = test.split("::")[-1].split("[")[0].strip()
        if re.fullmatch(r"\w+(?:\.\w+)+", n):            # a.module.Class.test_x
            n = n.rsplit(".", 1)[1]
        return bool(n) and (git(at, "grep", "-q", "-w", "-F", "-e", n, "HEAD").returncode == 0 or git(at, "cat-file", "-e", "HEAD:" + n).returncode == 0)
    return bool(tests) and all(there(t) for t in tests)


def to_report(config, o, said, tests=()):
    """The commit an order may be reported done at, in full: its branch's newest, with nothing in its copy left out of it. One with no copy:
    what was said. tests: those the report names, which may be there already."""
    if not o.get("copy") or o.get("status") != "picked":
        return said
    at, name = path(config, o), o["copy"]["name"]
    if not os.path.isdir(at):
        raise Refused("its copy is not there: %s" % at)
    newest, got = commit(at, "refs/heads/" + name), commit(at, said if re.fullmatch(r"[0-9a-f]{7,40}", said or "") else "-")
    if got is None:
        raise Refused("%s is no commit of its copy's, %s: its work is committed there, on the branch %s" % (said, at, name))
    if got != newest:
        raise Refused("%s is not the newest commit of its branch %s, which is %s: the branch as it stands is what is inspected and merged" % (
            said, name, (newest or "gone")[:12]))
    if got == o["copy"]["base"] and o.get("covers") and not (o.get("kind") == "code" and o.get("frozen")) and not _all_there(at, tests):
        raise Refused("%s is the commit its copy began from: nothing is committed there yet" % got[:12])
    lost = no_submodule(at, "refs/heads/" + config.spaces[o["copy"]["space"]]["branch"], got)
    if lost:
        raise Refused(lost)
    begun = [what for what in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
             if os.path.exists(os.path.join(at, git(at, "rev-parse", "--git-path", what).stdout.strip() or what))]
    if begun:                                     # git status says nothing of a conflict put right as the order had it
        raise Refused("its copy, %s, has a %s begun and not ended: end it with git and commit it, or give it up, and report the branch's newest commit" % (
            at, begun[0].split("_HEAD")[0].split("-")[0].lower().replace("_", "-")))
    unhide(at)
    left = dirty(at).split("\n")[0]
    if left:
        raise Refused("its copy, %s, holds what is not committed (%s): commit it, or take it away%s" % (at, left, "; a submodule behind its "
                      "commit, `factory copy submodules %s`" % o["id"] if os.path.exists(os.path.join(at, ".gitmodules")) else ""))
    return got


def set_aside(folder, now):
    """What stands where a copy is to be is kept beside it, for somebody to look into. It is no work tree any more: the next copy has its name,
    and git run in the one would change the other. -> where it is"""
    now = int(now)
    while os.path.lexists("%s.broken-%d" % (folder, now)):
        now += 1
    aside = "%s.broken-%d" % (folder, now)
    os.rename(folder, aside)
    if os.path.isfile(os.path.join(aside, ".git")):
        os.rename(os.path.join(aside, ".git"), os.path.join(aside, "git-was-here"))
    return aside


def _add(s, folder, c):
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    git(s["dir"], "worktree", "prune")
    there = commit(s["dir"], "refs/heads/" + c["name"])
    got = git(s["dir"], "worktree", "add", "-q", *((folder, c["name"]) if there else ("-b", c["name"], "--no-track", folder, c["base"])))
    why = (got.stderr or got.stdout).strip()[-300:] or "git worktree add failed" if got.returncode else submodules(folder, s["dir"])
    if why:
        git(s["dir"], "worktree", "remove", "--force", folder)
        raise Refused("no copy of %s could be made for %s: %s" % (c["space"], c["name"], why))
    bring_env(s["dir"], folder, ignored=True)


KEPT = "refs/copies/%s"                               # what copies held on no branch, each commit by itself: a later one may not come from it


def keep_commits(folder, name, space):
    """What was committed in a copy and only it holds is kept in the space. -> what is said of it, or None: nothing."""
    for lib in submodule_folders(folder):       # its own store goes with the copy
        path = os.path.relpath(lib, folder)
        if commit(lib) and not git(lib, "for-each-ref", "--contains", "HEAD", "refs/remotes").stdout.strip():
            there = os.path.join(space, path)
            if not os.path.exists(os.path.join(there, ".git")) or git(there, "-c", "protocol.file.allow=always", "fetch", "-q", lib,
                                                                      "HEAD:%s/%s" % (KEPT % name, commit(lib))).returncode:
                raise Refused("%s, a submodule in the copy of %s, holds a commit that is nowhere else, so the folder stays" % (lib, name))
    if commit(folder) and not git(folder, "for-each-ref", "--contains", "HEAD", "refs/heads", "refs/copies").stdout.strip():         # on no branch: nothing else would hold it
        at = "%s/%s" % (KEPT % name, commit(folder))
        if git(folder, "update-ref", at, "HEAD").returncode:
            raise Refused("the copy of %s holds commits that are on no branch and could not be kept, so the folder stays" % name)
        return "commits it held on no branch are at %s" % at


def keep(folder, name, space):
    """What a copy holds that nobody committed, into the space's stash, so that the folder may go. -> what is said of it, or None: nothing."""
    opened(folder)
    unhide(folder)
    for lib in submodule_folders(folder):
        if dirty(lib):
            raise Refused("%s, a submodule in the copy of %s, holds what is not committed, so the folder stays" % (lib, name))
    loose = keep_commits(folder, name, space)
    own = [n for n in git(folder, "ls-files", "--others", "--exclude-standard", "-z").stdout.split("\0") if n.endswith("/")]
    own += [n + "/" for n in held_as_repositories(folder) if n not in _named(folder) and os.path.exists(os.path.join(folder, n, ".git"))]
    if own:                                      # git stashes none, says nothing of it, and has only the name of one's commit where it was added
        raise Refused("%s in the copy of %s is a repository of its own, no submodule, so the folder stays" % (own[0], name))
    if not dirty(folder, "--ignore-submodules=all"):
        return loose
    was = commit(folder, "refs/stash")
    got = git(folder, *ME, "stash", "push", "-q", "--include-untracked", "-m", "factory: left in the copy of %s" % name)
    if commit(folder, "refs/stash") == was:      # else it is all in there, though git could not take away another user's files (a container's)
        raise Refused("what is not committed in %s could not be stashed (%s), so the folder stays" % (
            folder, " ".join((got.stderr or got.stdout or "git stash").split())[-200:]))
    return "; ".join(filter(None, [loose, "what was not committed there is in the space's stash (`git stash list`)"]))


def take_away(config, o):
    """An order is over: its folder goes, and its branch where all it holds is in the space's. What nobody committed is stashed first.
    -> what is left of it, or None."""
    c = o.get("copy")
    s = config.spaces.get(c["space"]) if c else None
    if s is None:
        return c and "its copy stays: %s is no space of factory.toml" % c["space"]
    folder, kept = path(config, o), None
    with lock(config):
        if os.path.lexists(folder) and not _of(folder, s["dir"]):
            set_aside(folder, time.time())
        if os.path.lexists(folder):
            try:
                kept = keep(folder, c["name"], s["dir"])
            except Refused as problem:
                return str(problem)
            got = git(s["dir"], "worktree", "remove", "--force", "--force", folder)
            if got.returncode:
                clear(folder)
        git(s["dir"], "worktree", "prune")
        with contextlib.suppress(OSError):
            os.remove(os.path.join(config.at_root(config.layout["tools_dir"]), "copies", c["name"] + ".lock"))
        shutil.rmtree(_env_seen(config, c["name"]), ignore_errors=True)
        branch = "refs/heads/" + c["name"]
        if commit(s["dir"], branch) is None:
            return kept
        if git(s["dir"], "merge-base", "--is-ancestor", branch, "refs/heads/" + s["branch"]).returncode:
            return "; ".join(filter(None, ["the branch %s stays in %s: it holds work that was never merged" % (c["name"], c["space"]), kept]))
        git(s["dir"], "branch", "-q", "-D", c["name"])
    return kept


def tidy(config, rec):
    """The copies of orders that are over go. -> [(order, what is said of it)]"""
    out = []
    for oid, o in rec.orders.items():
        if o.get("copy") and o["copy"]["space"] in config.spaces and o.get("status") in ("done", "withdrawn") and os.path.lexists(path(config, o)):
            out.append((oid, take_away(config, o) or "its copy is taken away"))
    sweep(config)
    old = time.time() - KEEP_PINS
    with contextlib.suppress(OSError):
        for pin in os.scandir(order_copies.pins(config)):          # which copy a subagent wrote to: it is long over
            if pin.stat().st_mtime < old:
                os.unlink(pin.path)
    over = {merge_log(config, o) for o in rec.orders.values() if o.get("copy") and o.get("status") in ("done", "withdrawn")}
    for log in glob.glob(os.path.join(glob.escape(top(config)), "*", "*.log")):
        with contextlib.suppress(OSError):                         # the merges' own process may take one away
            if log in over or os.path.basename(log) != "take-in.log" and os.stat(log).st_mtime < old and not os.path.isdir(log.removesuffix(".log")):
                os.unlink(log)
    return out


def unowned(config, rec):
    """[(folder, why)] of what is in the copies' folder and no order's that goes on, nor a housekeeping run's."""
    import housekeep
    mine = {path(config, o) for o in rec.orders.values() if o.get("copy") and o.get("status") in LIVE}
    mine |= {r.get("copy") for r in housekeep.last_runs(config).values() if r.get("outcome") in ("open", "merging")}
    out = []
    for space in sorted(os.listdir(top(config))) if os.path.isdir(top(config)) else []:
        folder = os.path.join(top(config), space)
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else [""]:
            if os.path.join(folder, name) not in mine and not name.endswith(".log"):
                out.append((os.path.join(folder, name).rstrip("/"),
                            "set aside as broken" if ".broken-" in name else "no order in work owns it"))
    return out


def check(config, rec):
    """What `factory check` says of the copies. -> [(rule, line)]"""
    return [("copy.unowned", "%s is in the copies' folder and %s: take out of it what is needed, then remove it with `git worktree remove` in "
             "its space, or by hand" % (folder, why)) for folder, why in unowned(config, rec)]


# ---------------------------------------------------------------- a run there, and what it proves

def sources(folder, said=None):
    """The folders of a space its modules are imported from. said: spaces.<name>.source. Found: `src` where it holds a module, and the top."""
    if said is not None:
        return [os.path.normpath(os.path.join(folder, x)) for x in said]
    src = os.path.join(folder, "src")
    return ([src] if modules(src) else []) + [folder]


NO_PACKAGE = ("src", "docs", "doc", "examples", "scripts", "tools", "benchmarks")          # with no __init__.py: folders of files, whose names others have too


def _holds_python(at, deep=3):
    """Whether a folder, or one in it, holds a module: a package may hold packages alone."""
    names = os.listdir(at)
    return any(n.endswith(".py") for n in names) or deep > 0 and any(
        n.isidentifier() and n not in ("tests", "test") and os.path.isdir(os.path.join(at, n)) and _holds_python(os.path.join(at, n), deep - 1) for n in names)


def modules(folder, deep=True):
    """The names a folder on the path gives an import: its packages, and its single modules. deep: a folder of packages alone is one too, which
    at a repository's top, where nobody has said its modules are, is as often no package."""
    out = set()
    with contextlib.suppress(OSError):
        for name in os.listdir(folder):
            at = os.path.join(folder, name)
            if name.endswith(".py") and name[:-3].isidentifier() and name not in NO_MODULE and not re.match(r"test_|.*_test\.py$", name):
                out.add(name[:-3])
            elif name.isidentifier() and name not in ("tests", "test") and (os.path.isfile(os.path.join(at, "__init__.py")) or (
                    name not in NO_PACKAGE and os.path.isdir(at) and _holds_python(at, 3 if deep else 0))):       # one with no __init__.py is a package too
                out.add(name)
    return out


def has_python(folder):
    """Whether a space holds Python that is no test and no tool's file: a new space's first tests, and a space in another language, hold none."""
    got = git(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.py").stdout.split("\0")
    return any(p and os.path.basename(p) not in NO_MODULE and not re.match(r"test_|.*_test\.py$", os.path.basename(p))
               and not {"tests", "test"} & set(p.split("/")[:-1]) for p in got)


class Run:
    """What one run of a space's tests said: its exit code, and whether it counts (why: None) as one on the copy."""

    def __init__(self, code, why, unset=False, full=False):
        self.code, self.why, self.full = code, why, full         # full: the disk was, as it failed
        self.unset = unset or NONE_LOADED in (why or "")         # the owner's setting is wanted, which no room can write

    @property
    def green(self):
        return self.code == 0 and self.why is None


def number(c):
    return naming.number_in("orders", c["name"]) or 0


def ports(slot):
    """A block of ports for one run: the order's own, or the next that no other run on this machine has, another factory's too, and nothing
    listens on. -> (what holds it, closed at the run's end; its number)"""
    folder = PORTS_FOLDER % os.getuid()
    os.makedirs(folder, mode=0o700, exist_ok=True)
    whose = os.lstat(folder)
    if not stat.S_ISDIR(whose.st_mode) or whose.st_uid != os.getuid():
        raise Refused("%s, where the runs of this machine's user take their ports, is not that user's: whoever looks after the machine takes "
                      "it away" % folder)
    for n in [slot + k for k in range(BLOCKS)]:
        h = open(os.path.join(folder, str(n % BLOCKS)), "a")
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            h.close()
            continue
        if free(FIRST_PORT + (n % BLOCKS) * PORTS):
            return h, n % BLOCKS
        h.close()
    raise Refused("no block of %d ports is free on this machine" % PORTS)


def free(first):
    for port in range(first, first + PORTS):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                return False
    return True


def surroundings(c, scratch, base):
    """The process environment of a run in a copy: a scratch folder, a block of ports and a name for its containers no other run has."""
    port, tag = FIRST_PORT + c["slot"] * PORTS, os.path.basename(scratch)
    run = os.path.join(scratch, "run")
    os.makedirs(run, mode=0o700, exist_ok=True)
    return dict(base, TMPDIR=scratch, TMP=scratch, TEMP=scratch, XDG_RUNTIME_DIR=run, COMPOSE_PROJECT_NAME=tag.lower().replace("_", "-"),
                COPY_ORDER=c["name"], COPY_PORT=str(port), COPY_PORTS="%d-%d" % (port, port + PORTS - 1), COPY_NAME=tag)


def judged(told, trees, must=True):
    """Why a run does not count, or None: trees: [(the space's name, its folder, the names of its modules, the
    folders they are in)]."""
    if must and trees[0][2] is None:
        return "no module of %s was found, so nothing shows what it tested: spaces.%s.source says which folders they are in, and [] that it has none" % (
            trees[0][0], trees[0][0])
    seen, asked = set(), {}
    with contextlib.suppress(OSError), open(told, encoding="utf-8", errors="replace") as h:
        for line in h:
            module, _, at = line.rstrip("\n").partition("\t")
            if at:
                asked.setdefault(module, set()).add(tuple(at.split("\t")))
    for space, folder, names, roots in trees:
        real = os.path.realpath(folder) + os.sep
        for module in sorted((names or set()) & set(asked)):
            from_ = asked[module]
            if not any(os.path.isfile(os.path.join(r, module, "__init__.py")) or os.path.isfile(os.path.join(r, module + ".py")) for r in roots):
                from_ = [at for at in from_ if len(at) > 1 or os.path.isdir(at[0])]         # a folder with no __init__.py: Python takes an installed library of its name before it
                if not from_:
                    continue
            # a package may have parts in more places than one: the first is searched first
            out = sorted(at[0] for at in from_ if not (os.path.realpath(at[0]) + os.sep).startswith(real))
            if out:
                return "it loaded %s's module %s from %s, not from the copy at %s" % (space, module, out[0], folder)
            seen.add(module)
    if must and trees[0][2] and not seen & trees[0][2]:
        kept = "" if os.path.exists(told) else ("; no Python of the run was seen at all: a command that sets PYTHONPATH keeps what is there, "
                                                "PYTHONPATH=<folder>:$PYTHONPATH (spaces.%s.test)" % trees[0][0])
        return NONE_LOADED + "%s's modules (%s), so nothing shows it tested them; spaces.%s.source says where they are%s" % (
            trees[0][0], ", ".join(sorted(trees[0][2])[:4]), trees[0][0], kept)
    return None


def tests(config, c, folder, test, base, out, minutes=None, args=(), others=(), of=None, wait=None):
    """Run a space's tests in a copy, and prove what they ran on. test: the command; base: the process environment; out: an open file for
    what it says; others: [(space, folder)] whose modules must come from these folders too; of: the space whose suite it is, where it is
    not the copy's own; wait: what waits for it in place of the minutes: its exit code, or None, stopped. -> Run"""
    trees = [(n, f, set().union(*(modules(r, deep=r != f or config.spaces[n]["source"] is not None) for r in roots)) if roots else set(), roots) for n, f, roots in (
        (n, f, sources(f, config.spaces[n]["source"])) for n, f in [(of or c["space"], folder)] + list(others))]
    trees[1:] = [(n, f, names - trees[0][2], roots) for n, f, names, roots in trees[1:]]       # a name both have is the suite's own
    with scratch_folder("copy", c) as scratch:
        return _tests(c, scratch, folder, test, base, out, minutes, args, trees, wait)


def _tests(c, scratch, folder, test, base, out, minutes, args, trees, wait=None):
    held, slot = ports(c["slot"])
    c = dict(c, slot=slot)
    try:
        told = os.path.join(scratch, "loaded-from")
        env = surroundings(c, scratch, base)
        first = [WITNESS] + [r for t in trees for r in t[3]]
        env.update(PYTHONPATH=os.pathsep.join(first + [PLUGIN] + [p for p in (base.get("PYTHONPATH"),) if p]), PWD=folder,
                   COPY_WITNESS=told, COPY_MODULES=",".join(sorted(set().union(*(t[2] for t in trees)))))
        line = test + "".join(" " + shlex.quote(a) for a in args)
        out.write("$ %s   (in %s)\n" % (line, folder))
        out.flush()
        import versions
        p = subprocess.Popen([sys.executable, "-I", versions.SPACECODE, "bash", "-c", line], stdin=subprocess.DEVNULL, stdout=out,
                             stderr=subprocess.STDOUT, cwd=folder, env=env, start_new_session=True)
        try:
            code = p.wait(None if minutes is None else minutes * 60) if wait is None else wait(p)
            code = 124 if code is None else code
        except subprocess.TimeoutExpired:
            out.write("stopped after %d minutes\n" % minutes)
            code = 124
        finally:
            versions.end(p)
        full = bool(code) and versions.is_full(scratch, folder)          # before the scratch folder goes, and the room it took is there again
        mine = trees[0]
        lost = not mine[2] and bool(mine[3]) and has_python(folder)
        return Run(code, judged(told, [(mine[0], mine[1], None if lost else mine[2], mine[3])] + trees[1:]), unset=lost, full=full)
    finally:
        held.close()


@contextlib.contextmanager
def scratch_folder(kind, c):
    """A folder of a run's own in the machine's temporary folder, held while the run goes on and gone after it: what one that was killed
    leaves, sweep takes."""
    folder = tempfile.mkdtemp(prefix="%s-%d-kit-" % (kind, number(c)), dir=tempfile.gettempdir())
    mine = _hold(folder)
    try:
        yield folder
    finally:
        clear(folder)
        os.close(mine)


@contextlib.contextmanager
def throwaway(config, o):
    """A copy of the space at the commit an order is reported at, for the inspector, whatever its room does in its own; gone afterwards."""
    sha, s = (o.get("report") or {}).get("commit"), config.spaces[o["copy"]["space"]]
    if not sha or commit(s["dir"], sha) is None:
        raise Refused("%s is reported at no commit: there is nothing to inspect" % o["id"])
    folder = tempfile.mkdtemp(prefix="ruled-%d-kit-" % number(o["copy"]))
    mine = _hold(folder)
    at = os.path.join(folder, os.path.basename(s["dir"]))
    try:
        with lock(config):
            got = git(s["dir"], "worktree", "add", "-q", "--detach", at, sha)
        why = (got.stderr or got.stdout).strip()[-200:] or "git worktree add failed" if got.returncode else submodules(at, s["dir"], path(config, o))
        if why:
            raise Refused("no copy of %s at %s could be made: %s" % (o["copy"]["space"], sha[:12], why))
        if os.path.isdir(path(config, o)):
            bring_env(path(config, o), at)
        else:
            bring_env(s["dir"], at, ignored=True)    # as a copy made again has them
        yield at
    finally:
        with lock(config):
            opened(folder)
            git(s["dir"], "worktree", "remove", "--force", "--force", at)
            clear(folder)
            git(s["dir"], "worktree", "prune")
        os.close(mine)


def env_files(folder):
    """The settings files git does not hold (a .env) in a checkout, by their paths in it."""
    import outgoing
    held = git(folder, "ls-files", "--others", "-z", "--", *(":(glob,icase)**/" + n for n in outgoing.ENV_FILES)).stdout.split("\0")
    return [n for n in held if n and not set(outgoing.NOT_OURS) & set(n.split("/")) and any(fnmatch.fnmatchcase(os.path.basename(n).lower(), p) for p in outgoing.ENV_FILES)]


def merge_log(config, o):
    """What the suites said at an order's last merge (bin/merging.py): beside its copy, where its room may read. It goes with the merge; that
    of one not merged stays a while after the copy (tidy)."""
    return path(config, o) + ".log"


def suite_log(config, space):
    """What a space's suite said as it was run once at the intake (bin/takein.py), beside the merges' own."""
    return os.path.join(top(config), space, "take-in.log")


def _env_seen(config, name):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "copies", name + ".env")


def note_env(config, name, there, branch):
    """What the settings files at the top of a copy hold is known to every later scan (outgoing.secret_files), though a merge's suites run
    without them: the order may come back, and its room write a value of theirs into a file. Nothing is put back from there. One further down
    may be any test's own, there as in the copy; and what the branch holds of such a file is no secret."""
    import outgoing
    kept = _env_seen(config, name)
    for path in env_files(there):
        if "/" in path or path.lower().endswith(outgoing.NO_SECRETS):
            continue
        try:
            with open(os.path.join(there, path), "rb") as h:
                holds = h.read()
        except OSError:                              # a link to nothing, or one nobody may read: no scan could read it either
            continue
        public = set(raw(there, "cat-file", "blob", "%s:%s" % (branch, path)).stdout.splitlines())
        holds = b"\n".join(line for line in holds.splitlines() if line not in public)
        os.makedirs(kept, mode=0o700, exist_ok=True)
        to = os.path.join(kept, hashlib.sha256(holds).hexdigest()[:16] + ".env")
        with os.fdopen(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as h:
            h.write(holds)


def bring_env(source, there, ignored=False, only=None):
    """The settings files git does not hold (a .env), brought into another checkout: a suite may need them, and passes in the copy with them.
    ignored: those git ignores alone, so that the checkout is clean; only: those of these paths. -> the paths"""
    brought = []
    for name in env_files(source) if only is None else only:
        to = os.path.join(there, name)
        if ignored and git(there, "check-ignore", "-q", "--", name).returncode:
            continue
        home = os.path.dirname(to)
        brought.append(name)
        if order_copies.under(os.path.realpath(home), os.path.realpath(there)) and not os.path.lexists(to):       # no link leads it out of there
            with contextlib.suppress(OSError):
                os.makedirs(home, exist_ok=True)     # one git holds nothing of
                shutil.copy2(os.path.join(source, name), to)
    return brought


@contextlib.contextmanager
def cleaned_up():
    """A program told to end takes its folders away first: by itself Python leaves at once."""
    def leave(number, frame):
        raise SystemExit(128 + number)
    was = [(s, signal.signal(s, leave)) for s in (signal.SIGTERM, signal.SIGHUP)]
    try:
        yield
    finally:
        for s, before in was:
            signal.signal(s, before)


def _hold(folder):
    """Lock a run's folder, for as long as the program goes on. -> the lock, for os.close, or None: another holds it."""
    fd = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)


def sweep(config):
    """What a run that was killed outright left in the machine's temporary folder goes: one that goes on holds the folder's lock (_hold)."""
    gone = False
    with contextlib.suppress(OSError):
        for f in os.scandir(tempfile.gettempdir()):
            if re.fullmatch(r"(?:ruled|copy)-\d+-kit-\w+", f.name) and f.is_dir(follow_symlinks=False):
                is_ = f.stat(follow_symlinks=False)
                if is_.st_uid == os.getuid() and time.time() - is_.st_mtime > 60:        # not one just made, and not held yet
                    over = _hold(f.path)
                    if over is not None:
                        clear(f.path)
                        os.close(over)
                        gone = gone or not os.path.lexists(f.path)
    for s in config.spaces.values() if gone else ():
        with lock(config):
            git(s["dir"], "worktree", "prune")


def environment(config, o):
    """The process environment an order's tests run in: its room's, with the libraries of the factory's list, else the caller's own."""
    import versions
    env = o.get("env") or versions.session_env(config, o.get("agent"))
    if env and os.path.isdir(versions.prefix(config, env)):
        return versions.surroundings(config, env)
    return dict(os.environ, PYTHONNOUSERSITE="1")


USAGE = """usage: factory copy <order>                       the folder of the order's own copy, and its branch
       factory copy test <order> [arguments]      its space's tests there (spaces.<name>.test, the arguments after it),
                                                  and whether the run counts: that they loaded the copy's own modules
       factory copy submodules <order>            its submodules at the commits its branch has them at"""


MERGED_NOW = "%s is confirmed: its copy is the kit's until it is merged, or sent back"


def _order(config, oid, there=True):
    """An order with a copy of its own. there: its folder has to stand."""
    import board
    orders = board.load(config.vault_dir).orders
    o = orders.get(naming.find(orders, "orders", oid))
    if o is None:
        raise Refused("%s is no work order of the board" % oid)
    if not o.get("copy"):
        raise Refused("%s has no copy of its own: %s" % (oid, "it is made when the order is picked" if not o.get("picked_at") else
                                                       "it works in its space's folder"))
    if o["copy"]["space"] not in config.spaces:
        raise Refused("%s has a copy of %s, which is no space of factory.toml now: the owner puts its entry back" % (oid, o["copy"]["space"]))
    if there and not os.path.isdir(path(config, o)):
        raise Refused("the copy of %s is not there: %s; it is made again when the order is picked" % (oid, path(config, o)))
    return o


def body(argv, ctx):
    """`factory copy`, through the guard every fleet command shares; an agent runs it in its own session."""
    import board
    import fleetlib
    config = fleetlib.config()
    try:
        if argv[:1] == ["test"] and len(argv) > 1:
            who, _ = board.caller(config)
            o = _order(config, argv[1], there=who != config.inspector)        # the inspector's run makes its own, from the commit reported
            if who not in ("owner", o["agent"], config.inspector):
                raise Refused("%s is %s's order: its tests are its agent's to run, or the inspector's" % (o["id"], o["agent"]))
            c = o["copy"]
            test = config.spaces[c["space"]]["test"]
            if not test:
                raise Refused("%s has no test command: spaces.%s.test in factory.toml, the owner's to write" % (c["space"], c["space"]))
            sys.stdout.flush()
            with cleaned_up(), throwaway(config, o) if who == config.inspector else contextlib.nullcontext(path(config, o)) as at, \
                    contextlib.nullcontext(True) if who == config.inspector else used(config, c["name"]) as mine:
                if not mine or who == o["agent"] and o["status"] == "confirmed":
                    raise Refused(MERGED_NOW % o["id"])
                got = tests(config, c, at, test, environment(config, o), sys.stdout, args=argv[2:])
            print("%s: exit %d; %s" % (o["id"], got.code, "it counts: its modules came from the copy" if got.why is None else
                                       "IT DOES NOT COUNT: " + got.why))
            raise SystemExit(got.code or (0 if got.why is None else 3))
        if argv[:1] == ["submodules"] and len(argv) == 2:
            o = _order(config, argv[1])
            if board.caller(config)[0] not in ("owner", o["agent"]):
                raise Refused("%s is %s's order: its copy is its agent's to work in" % (o["id"], o["agent"]))
            with used(config, o["copy"]["name"]) as mine:
                if not mine or o["status"] == "confirmed":
                    raise Refused(MERGED_NOW % o["id"])
                why = submodules(path(config, o), config.spaces[o["copy"]["space"]]["dir"])
            if why:
                raise Refused("its submodules cannot be had: " + why)
            print("%s: its submodules are at the commits its branch has them at" % o["id"])
            return
        if len(argv) == 1 and argv[0] not in ("-h", "--help", "test", "submodules"):
            o = _order(config, argv[0])
            print("%s\nbranch %s, from %s of %s; its tests' ports from %d to %d, or the next free ones" % (
                path(config, o), o["copy"]["name"], o["copy"]["base"][:12], o["copy"]["space"],
                FIRST_PORT + o["copy"]["slot"] * PORTS, FIRST_PORT + (o["copy"]["slot"] + 1) * PORTS - 1))
            return
        print(USAGE)
        raise SystemExit(0 if argv[:1] in (["-h"], ["--help"]) else 2)
    except (Refused, board.Refused, board.Unreadable) as problem:
        fleetlib.refuse(str(problem))
