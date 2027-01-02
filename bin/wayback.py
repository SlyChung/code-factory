#!/usr/bin/env python3
"""wayback.py -- V20 (K5): a way back from an install that stops part way, or that the owner wants undone.

Before `factory apply kit vN` changes anything it makes a restore point beside factory.toml, `way-back/`:
  point.json  what the factory was: the release and the kit's commit, the vault's commit, the letters there were,
              each crew repository's hook path, the text of each root-owned part (or that it was not there), the
              folders and files that were not there yet, and the agents' tmux sessions
  files/      copies of factory.toml, the tools folder (the pinned fence, the floor, the record of settings) and each
              agent's CLAUDE.md and .claude/ (a vault that is not a git repository: the vault too)
  back.py     this file: the restore runs from here, whatever release the kit's checkout is at (an older installer
              takes no new command), with the standard library alone

    python3 <factory folder>/way-back/back.py [--apply [--accept-loss <token>]]

puts every one of those back as it was, by sudo where a part is root-owned, commits the vault's files as they were
(the install's commits stay in its history), moves every letter the mailboxes did not have out of them (never
deleted: the second review of #48), takes away the folders and files the install added, checks the kit out at the old
release's tag, detached (the commit it was at when there is no tag), reads HEAD back, and removes the point: the
factory starts on its old release. Without --apply it says what it would do. It refuses while any agent's session
runs (factory down first) and inside a Claude Code session.

The owner's rulings of 2026-12-05 (#48): the way back is allowed after v20 work exists, with a list and an explicit
acceptance. An install that finishes stamps its end (`installed.json`: the letters, the vault's commit and its pages not
committed, as they stood). From then on the dry run and the real run both list what going back loses since that end:
each letter filed or moved, each vault page not committed (changed or new), each board record changed, each page
committed. The list has a token, ten hex figures of its digest, which changes when the list does; --apply goes back only
with `--accept-loss <that token>`, and refuses without it, changing nothing. No mail file is ever deleted: every
letter the mailboxes did not have at the point, the install's own and those on the list alike, moves under its
mailbox's path to `way-back-letters-<date>/` beside factory.toml, outside the mailboxes, before anything else is done,
and the plan names each. A run stopped part way has no end stamped, so nothing on the list can be told from the
install's own work, and --apply alone goes back; a letter filed since is still kept, and named.

The point is kept after an install that finishes: the board's conversion keeps what it replaced until `factory verify`
has passed and the owner takes it away (`factory apply kit forget`). Nothing in the monitor's history is in it or
touched by it: the ledger's repair stays a command the owner runs. The install refuses a new release while a point
from another is kept.
"""
import contextlib
import datetime
import fcntl
import filecmp
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time

NAME = "way-back"
INSTALLED = "installed.json"               # the install's end, stamped (the rulings of 2026-12-05)
VAULT_BACK = "vault-back"                  # the way back's own vault commit, so a run again does not list it
REGISTRY = "factories.json"              # the machine's registry: only this factory's entry goes back
KIT_KEPT = "way-back-kit-"                 # + the date: the kit files repairs changed since the install, as they were
KEPT = "way-back-letters-"                 # + the date: the letters filed since the install, outside the mailboxes
KILL = "FACTORY_TEST_KILL_AFTER"           # the tests' way to stop an install dead after a named step


def point_dir(config):
    return os.path.join(os.path.dirname(config.path), NAME)


def step(name):
    """An install's step is done: the tests stop the run here, as a kill would."""
    if os.environ.get(KILL) == name:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(137)


def read_point(folder):
    try:
        with open(os.path.join(folder, "point.json"), encoding="utf-8") as h:
            point = json.load(h)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise RuntimeError("the way back %s cannot be read (%s)" % (folder, e))
    return point if isinstance(point, dict) else None


def command(folder):
    return "python3 %s --apply" % os.path.join(folder, "back.py")


# ---------------------------------------------------------------- the point (in the kit, at the install)

def _git(cwd, *args):
    return subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True)


def _listing(top):
    """{rel: "f"|"d"} of everything under top."""
    out = {}
    for d, dirs, files in os.walk(top):
        for n in dirs:
            out[os.path.relpath(os.path.join(d, n), top)] = "d"
        for n in files:
            out[os.path.relpath(os.path.join(d, n), top)] = "f"
    return out


def _text(path):
    try:
        with open(path, encoding="utf-8") as h:
            return h.read()
    except FileNotFoundError:
        return None


def _untracked(repo):
    """The files git neither tracks nor ignores in a repository."""
    r = _git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(p for p in r.stdout.split("\0") if p) if r.returncode == 0 else []


def _modified(repo):
    """The tracked files changed and not committed (staged or not, removed included) in a repository."""
    r = _git(repo, "diff", "--name-only", "-z", "HEAD")
    return sorted(p for p in r.stdout.split("\0") if p) if r.returncode == 0 else []


def owner_records(config):
    """v21.1 (K1, K2): the monitor's owner records, by real path: the remembered devices and the front door's secret.
    The point keeps no copy of them (beside factory.toml no fence keeps an agent from a copy), and going back leaves the
    live ones as they are: a device remembered or revoked since stays so, and an old secret never works again."""
    tools = config.at_root(config.layout["tools_dir"])
    out = {os.path.realpath(os.path.join(tools, "monitor", "devices.json"))}
    door = (getattr(config, "monitor", None) or {}).get("front_door_secret_file")
    if door:
        out.add(os.path.realpath(config.at_root(door)))
    mcp = (getattr(config, "mcp", None) or {}).get("secret_file")     # the first review: the MCP server's secret too
    if mcp:
        out.add(os.path.realpath(config.at_root(mcp)))
    key = (getattr(config, "tracker", None) or {}).get("key_file")     # v2.0.0 (part 5, K1): the tracker's key, and
    if isinstance(key, str):                                           # what is up there, which no way back takes down
        out.add(os.path.realpath(config.at_root(key)))
    out.add(os.path.realpath(os.path.join(tools, "tracker", "posts.json")))
    out.add(os.path.realpath(os.path.join(tools, "versions", "merges")))       # part 3, K2: held while a space's merge is
    out.add(os.path.realpath(versions_lock(config)))      # part 2, K2: held while a change of version is made
    return out


def _locks(point):
    """v2.0.0 (part 6, K1): the locks this way back holds (kits_work_held): replaced by copies, they would hold nobody."""
    folder = _repairs_folder(point)
    return [os.path.join(os.path.realpath(folder), k + ".lock") for k in WORK] if folder else []


def stop_marks(point):
    """v2.0.0 (part 6, K1): what the owner stopped (factory-up's marks) stays where it is, never taken away and never put back
    from the point: the point's own are from before the install, and with them, or with none for a moment, the timer would
    start a factory the owner has down."""
    top = os.path.join(os.path.realpath(point["tools"]), "launch") if point.get("tools") else None
    return [os.path.join(top, n) for n in os.listdir(top) if n.endswith((".owner", ".undone"))] if top and os.path.isdir(top) else []


def owner_folders(config):
    """v2.0.0 (part 5, K1): the folders that are an owner record whole: the tracker's (an older key, what a stopped command
    left, what a pass is writing now). Never copied, and never looked into on the way back."""
    return [os.path.realpath(os.path.join(config.at_root(config.layout["tools_dir"]), "tracker"))]


def _left_out(d, names, owners, folders):
    """What of a folder a point does not copy."""
    return {x for x in names if x == "__pycache__" or os.path.realpath(os.path.join(d, x)) in owners | set(folders)}


def _kept_under(point, top):
    """v21.1: the live owner records under a folder (or the record itself): each a plain file at its own stored path,
    no link on the way (owner_problems refuses the way back before anything else)."""
    real_top = os.path.realpath(top)
    folders = {p for p in point.get("owner_folders") or () if p.startswith(real_top + os.sep) and os.path.isdir(p)
               and os.path.realpath(p) == p}
    return folders | {p for p in list(point.get("owner_records") or ()) + _locks(point) + stop_marks(point)
                      if (p == real_top or p.startswith(real_top + os.sep)) and os.path.isfile(p) and not os.path.islink(p)
                      and os.path.realpath(p) == p and not any(p.startswith(f + os.sep) for f in folders)}


def _under(path, top):
    """A path is the folder or below it, by the folder's path as written or its real path."""
    return any(path == t or path.startswith(t + os.sep) for t in {os.path.abspath(top), os.path.realpath(top)})


def _linked(point, tops):
    """The owner records reached through a link (the record itself, or a folder on its way, the factory's own
    included) whose stored path or real path lies under any of these folders: the way back clears those, and could
    lose what the link leads to."""
    out = []
    for p in point.get("owner_records") or ():
        if not os.path.lexists(p):
            continue
        real = os.path.realpath(p)
        if real != p and any(_under(p, t) or _under(real, t) for t in tops):
            out.append(p)
    return out


def _refuse_linked(point, path):
    """Checked again just before a folder is cleared: a record reached through a link is never cleared away."""
    linked = _linked(point, [path])
    if linked:
        raise RuntimeError("%s is reached through a link: %s was not touched; put the record back at that path as a "
                           "plain file and run this again" % (linked[0], path))


def owner_problems(point, folder):
    """v21.1 (the reviews): why the way back cannot keep the live owner records where they are -> [lines]; checked
    before anything is changed, in the dry run as in --apply. A record reached through a link (the record itself, or a
    folder on its way), or a copy with a file or a link where a folder holding a record is."""
    out = []
    tops = [s["path"] for s in point.get("saved") or () if s.get("tree")] + list(point.get("absent") or ())
    for p in _linked(point, tops):
            out.append("%s is reached through a link: put it back at that path as a plain file, with no link on the "
                       "way, and run this again" % p)
    for s in point.get("saved") or ():
        if not s.get("tree"):
            continue
        kept = _kept_under(point, s["path"])
        copy = os.path.join(folder, "files", s["copy"])
        real = os.path.realpath(s["path"])
        for h in sorted(_holders(s["path"], kept)):
            there = os.path.join(copy, os.path.relpath(h, real))
            if os.path.lexists(there) and (os.path.islink(there) or not os.path.isdir(there)):
                out.append("%s holds the owner's records, and the copy to put back has a %s there: copy the records "
                           "somewhere outside %s, go back, then put them back at their paths" % (
                               h, "link" if os.path.islink(there) else "file", s["path"]))
    return out


def _holders(top, kept):
    """The folders, by real path, from a folder down to each owner record kept under it."""
    real = os.path.realpath(top)
    out = set()
    for k in kept:
        d = os.path.dirname(k)
        while d == real or d.startswith(real + os.sep):
            out.add(d)
            d = os.path.dirname(d)
    return out


def _clear(path, kept):
    """Everything under a folder taken away but the owner records kept (plain files at their own real paths) and the
    folders that hold them; every link is removed, never followed. Nothing kept is moved, copied or written, so no
    failure part way (a full disk, a mount) can lose one (the reviews of v21.1)."""
    real = os.path.realpath(path)
    holders = _holders(path, kept)
    for d, dirs, names in os.walk(real, topdown=False):
        if any(d == k or d.startswith(k + os.sep) for k in kept):
            continue                              # in a folder kept whole
        for n in names:
            p = os.path.join(d, n)
            if os.path.islink(p) or p not in kept:
                os.remove(p)
        for n in dirs:
            p = os.path.join(d, n)
            if os.path.islink(p):
                os.remove(p)
            elif p not in holders and p not in kept:
                shutil.rmtree(p)


def put_back_tree(point, path, copy):
    """A folder put back from its copy. The live owner records under it (the point keeps no copy of them) stay where
    they are, untouched: the rest is cleared around them and the copy laid over, never over a record. A copy that has a
    file or a link where a folder holding a record is refuses before anything is cleared."""
    _refuse_linked(point, path)
    kept = _kept_under(point, path)
    if not kept:
        if os.path.lexists(path):
            shutil.rmtree(path)
        shutil.copytree(copy, path, symlinks=True)
        return
    real = os.path.realpath(path)
    for h in sorted(_holders(path, kept)):
        there = os.path.join(copy, os.path.relpath(h, real))
        if os.path.lexists(there) and (os.path.islink(there) or not os.path.isdir(there)):
            raise RuntimeError("%s holds the owner's records, and the copy to put back has a %s there (%s): this "
                               "folder was not put back" % (h, "link" if os.path.islink(there) else "file", there))
    _clear(path, kept)
    shutil.copytree(copy, real, symlinks=True, dirs_exist_ok=True,
                    ignore=lambda d, names: {n for n in names if os.path.join(
                        real, os.path.relpath(os.path.join(d, n), copy)) in kept})


def take_away(point, path):
    """A folder or file the point says was not there yet, taken away; the live owner records under it stay. A link is
    removed itself, which never touches what it points to."""
    if os.path.islink(path):
        os.remove(path)
        return
    _refuse_linked(point, path)
    kept = _kept_under(point, path)
    if kept:
        if os.path.isdir(path):
            _clear(path, kept)
        return
    if os.path.isdir(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.remove(path)


def make_point(config, release, kit, repos, root_files, root_dirs, hooks_path_of, kit_changed=(), first=False):
    """Write the restore point unless one for this release is kept already (a run stopped part way, run again, keeps the
    first). Refused when one from another install is kept. first: a factory being put together, whose agents' folders are made
    after the install and not by it: going back leaves them, and what is worked on in them. -> (folder, made now)."""
    folder = point_dir(config)
    old = read_point(folder)
    if old is not None:
        if old.get("to") != release:
            raise RuntimeError("a way back from the install of %s is kept at %s: go back with `%s`, or take it away "
                               "with `factory apply kit forget` once that install's `factory verify` has passed"
                               % (old.get("to"), folder, command(folder)))
        return folder, False
    with _no_change({"versions_lock": versions_lock(config)}) as mine:       # else the record is of before a change, and the board of after it
        if not mine:
            raise RuntimeError("a change of version is being made in the background: try again once it has ended (`factory versions` says)")
        return _write_point(config, folder, release, kit, repos, root_files, root_dirs, hooks_path_of, kit_changed, first)


def versions_lock(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "versions", "lock")


def _write_point(config, folder, release, kit, repos, root_files, root_dirs, hooks_path_of, kit_changed, first=False):
    tmp = folder + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "files"))
    saved, absent, n = [], [], 0
    owners = owner_records(config)               # v21.1: never copied, never rolled back

    def ignore(d, names):
        return _left_out(d, names, owners, owner_folders(config))

    def keep(path, tree):
        nonlocal n
        if not os.path.lexists(path):
            absent.append(path)
            return
        n += 1
        copy = os.path.join(tmp, "files", str(n))
        if tree:
            shutil.copytree(path, copy, symlinks=True, ignore=ignore)
        else:
            shutil.copy2(path, copy)
        saved.append({"path": path, "copy": str(n), "tree": tree})

    keep(config.path, False)
    keep(config.at_root(config.layout["tools_dir"]), True)
    # v2.0.0 (part 2, K2): the list of versions goes back with its record and the board, which are in the folders kept; an
    # environment that is gone by then is built again
    import versions
    listed = versions.list_path(config)
    if os.path.lexists(listed) and not _under(listed, config.at_root(config.layout["tools_dir"])):      # none yet: one written since is the owner's
        keep(listed, False)
        saved[-1]["aside"] = True
    for rel in kit_changed or ():               # v20.5 (K4): a repaired or hand-changed kit file, put back after the
        keep(os.path.join(kit, rel), False)     # checkout of the old release

    # v19.6 (K1), carried by V20 (A5): the pace's record, where an install crossing v19.6 takes its anchor
    keep(os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "pace.json"), False)
    for stem, a in sorted(config.agents.items()):
        d = config.at_root(a["dir"])
        if not os.path.isdir(d):
            absent += [] if first else [d]
            continue
        for name, tree in (("CLAUDE.md", False), (".claude", True)):
            if not first or os.path.lexists(os.path.join(d, name)):        # a room is not the first install's: nothing in it is taken away
                keep(os.path.join(d, name), tree)
    vault = config.vault_dir
    head = _git(vault, "rev-parse", "HEAD") if os.path.isdir(os.path.join(vault, ".git")) else None
    if head is None or head.returncode != 0:
        keep(vault, True)
        vault_head = None
    else:
        vault_head = head.stdout.strip()
    vault_dirty = []                    # V20 addendum (A5): a tracked page changed and not committed comes back as it was
    for rel in (_modified(vault) if vault_head else []):
        path = os.path.join(vault, rel)
        if os.path.isfile(path) and not os.path.islink(path):
            n += 1
            shutil.copy2(path, os.path.join(tmp, "files", str(n)))
            vault_dirty.append({"rel": rel, "copy": str(n)})
        elif not os.path.lexists(path):
            vault_dirty.append({"rel": rel, "copy": None})
    mail = config.at_root(config.layout["correspondence"])
    import pushing
    branch = _git(kit, "symbolic-ref", "-q", "--short", "HEAD")
    point = {
        "made": time.time(), "from": config.kit_release, "to": release, "config": config.path,
        "tools": config.at_root(config.layout["tools_dir"]), "kit": kit, "kit_commit": _git(kit, "rev-parse", "HEAD").stdout.strip(),
        "kit_branch": branch.stdout.strip() if branch.returncode == 0 else None,
        "vault": vault, "vault_head": vault_head, "mail": mail, "mail_had": _listing(mail),
        "vault_untracked": _untracked(vault) if vault_head else [], "vault_dirty": vault_dirty,
        "repos": {r: hooks_path_of(r) for r, _ in repos},
        "root": [{"path": p, "mode": mode, "text": _text(p)} for p, mode in root_files],
        "root_dirs": [d for d in root_dirs if not os.path.isdir(d)],
        "saved": saved, "absent": absent, "owner_records": sorted(owners), "owner_folders": owner_folders(config),
        "push": pushing.places(config),
        "sessions": sorted(config.session(s) for s in config.agents),
        "versions_lock": versions_lock(config),
    }
    with open(os.path.join(tmp, "point.json"), "w", encoding="utf-8") as h:
        json.dump(point, h, indent=1, sort_keys=True)
    shutil.copyfile(os.path.abspath(__file__), os.path.join(tmp, "back.py"))
    os.replace(tmp, folder)                       # whole or not at all
    return folder, True


def _heads(repo):
    """Every commit a crew repository's branches and HEAD point at: what its work was at the install's end."""
    r = _git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads")
    out = set(r.stdout.split()) if r.returncode == 0 else set()
    r = _git(repo, "rev-parse", "-q", "--verify", "HEAD")
    if r.returncode == 0 and r.stdout.strip():
        out.add(r.stdout.strip())
    return sorted(out)


def _sha(path):
    try:
        with open(path, "rb") as h:
            return hashlib.sha256(h.read()).hexdigest()
    except (FileNotFoundError, IsADirectoryError):
        return None


def stamp_installed(config):
    """The install has come to its end: what the mail and the vault were then, so the way back can say what is lost
    since (the rulings of 2026-12-05). Nothing when no point is kept; a stamp already there is kept. -> the stamp's
    path or None."""
    folder = point_dir(config)
    point = read_point(folder)
    if point is None:
        return None
    path = os.path.join(folder, INSTALLED)
    if os.path.exists(path):                   # the first end is the end: an apply again after it writes nothing
        return path
    vault = point["vault"]
    head, pages = None, {}
    if point.get("vault_head"):
        r = _git(vault, "rev-parse", "HEAD")
        head = r.stdout.strip() if r.returncode == 0 else None
        for rel in _modified(vault) + _untracked(vault):
            pages[rel] = _sha(os.path.join(vault, rel))
    stamp = {"t": time.time(), "mail": _listing(point["mail"]) if os.path.isdir(point["mail"]) else {},
             "vault_head": head, "pages": pages,
             "repos": {repo: _heads(repo) for repo in sorted(point["repos"])}}
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(stamp, h, indent=1, sort_keys=True)
    os.replace(path + ".tmp", path)
    return path


def forget(config, applied):
    """The owner takes the point away, once the install's read-back has passed."""
    folder = point_dir(config)
    point = read_point(folder)
    if point is None:
        return "no way back is kept (%s)" % folder
    if applied.get("release") != point.get("to") or applied.get("pending"):
        raise RuntimeError("the install of %s has not been read back yet: `factory verify` first; the way back stays "
                           "at %s" % (point.get("to"), folder))
    shutil.rmtree(folder)
    return "the way back from %s to %s is taken away (%s)" % (point.get("from"), point.get("to"), folder)


# ---------------------------------------------------------------- the way back (from the point's own folder)

def kit_target(point):
    """-> (commit, words): where the kit goes back to. The old release's tag, detached, wherever a branch went since
    (the second review of #48); the commit the point recorded when there is no such tag."""
    kit, tag = point["kit"], point.get("from")
    r = _git(kit, "rev-parse", "--verify", "-q", "refs/tags/%s^{commit}" % tag) if tag else None
    if r is not None and r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip(), "%s's tag" % tag
    return point["kit_commit"], "the commit it was at (no tag %s)" % tag


def _own(point, entry):
    return isinstance(entry, dict) and os.path.realpath(str(entry.get("config") or "")) == \
        os.path.realpath(point["config"])


def registry_text(point, part):
    """-> (the registry's text to put back, the other factories it keeps). The second review of #48 (N8): this
    factory's own entry as it was at the point (none, when it had none) and every other factory's as it is now, so a
    factory registered since the install, a rehearsal made since, keeps its entry. A registry the install made goes
    only when no other factory is in it; with others it keeps theirs, and its folder stays (the owner's default)."""
    try:
        old = json.loads(part["text"]) if part["text"] is not None else {}
    except ValueError:
        return part["text"], []
    try:
        with open(part["path"], encoding="utf-8") as h:
            now = json.load(h)
    except (OSError, ValueError):
        return part["text"], []
    others = {slug: e for slug, e in (now.get("factories") or {}).items() if not _own(point, e)}
    if part["text"] is None and not others:                # the install made it and nobody else is in it
        return None, []
    data = dict(old) if part["text"] is not None else {k: v for k, v in now.items() if k != "factories"}
    mine = {slug: e for slug, e in (old.get("factories") or {}).items() if _own(point, e)}
    data["factories"] = dict(others, **mine)
    return json.dumps(data, indent=1, sort_keys=True) + "\n", sorted(others)


def _root_text(point, part):
    if os.path.basename(part["path"]) == REGISTRY:
        return registry_text(point, part)
    return part["text"], []


def _held(point, d):
    """-> the factories whose entries keep the folder d, one the install made: a registry in it kept for them (N8)."""
    held = []
    for r in point["root"]:
        if r["text"] is None and os.path.realpath(r["path"]).startswith(os.path.realpath(d) + os.sep):
            text, others = _root_text(point, r)
            if text is not None:
                held += others
    return held


def _of_the_pushes(point):
    """What the owner set up since for the pushes, which an older release knows nothing of -> [a line], or []"""
    places = point.get("push") or []
    return ["the push key, its helper and its sudoers line stay, and the release gone back to has no command that takes them away: "
            "`sudo rm -rf %s`, and revoke the key at your remote" % " ".join(shlex.quote(p) for p in places)] if any(os.path.lexists(p) for p in places) else []


def left_open(point, commit):
    """v2.0.0 (part 5, K1, K4): the keys, and the documents delivered, kept in a folder that the release gone back to does
    not close -> [a line each]."""
    hook, out = _git(point["kit"], "show", "%s:hooks/read_fence/hook.py" % commit), []
    if _git(point["kit"], "cat-file", "-e", "%s:bin/pushing.py" % commit).returncode:           # v2.0.0 (part 3, K3): root's, for the pushes
        out = _of_the_pushes(point)
    if "tracker/tracker.key" in hook.stdout:
        return out
    keys = [os.path.join(d, n) for d in point.get("owner_folders") or () if os.path.isdir(d) for n in sorted(os.listdir(d))
            if not n.startswith(("posts.json", "desk.json", "ours.jsonl")) and n != "documents" and not n.endswith(".lock")]      # what else is there is one
    docs = [os.path.join(d, "documents") for d in point.get("owner_folders") or () if os.path.isdir(os.path.join(d, "documents"))
            and os.listdir(os.path.join(d, "documents"))]
    return out + (["%s: the release gone back to does not keep agents from it: delete it, and revoke the key at your tracker"
             % ", ".join(keys)] if keys else []) + [
        "%s: the documents posted for the vault: the release gone back to does not keep agents from them. Where one may not be "
        "read, move it out; leave desk.json, the record of what was delivered" % d for d in docs]


def plan(point, folder):
    out = ["go back from the install of %s to %s:" % (point["to"], point["from"])]
    commit, words = kit_target(point)
    out.append("  the kit checked out at %s, detached: %s%s" % (
        commit[:12], words, ("; the branch %s stays where it is" % point["kit_branch"]) if point.get("kit_branch")
        else ""))
    for s in point["saved"]:
        out.append("  %s put back as it was" % s["path"])
    for p in point["absent"]:
        if os.path.lexists(p):
            out.append("  %s taken away: the install made it" % p)
    if point.get("vault_head"):
        out.append("  the vault's files as at its commit %s, committed (its history keeps the install's)"
                   % point["vault_head"][:12])
    letters = new_letters(point)
    if letters:
        out.append("  %d letter%s the mailboxes did not have moved, never deleted, to %s<date>/ beside factory.toml, "
                   "outside the mailboxes:" % (len(letters), "" if len(letters) == 1 else "s", KEPT))
        out += ["    %s" % rel for rel in letters]
    folders = [rel for rel in added_mail(point) if rel not in letters]
    if folders:
        out.append("  %d folder%s the install added to %s taken away once empty" % (
            len(folders), "" if len(folders) == 1 else "s", point["mail"]))
    for repo, hp in sorted(point["repos"].items()):
        out.append("  %s: core.hooksPath %s" % (repo, hp or "unset"))
    for r in point["root"]:
        text, others = _root_text(point, r)
        if _text(r["path"]) != text:
            if r["text"] is None and text is not None:     # N8: the install made it; others registered since
                out.append("  %s kept (sudo): the install made it; this factory's entry taken out, and %s, registered "
                           "since, kept as now (they have no dispatcher until one is installed again)"
                           % (r["path"], ", ".join(others)))
                continue
            out.append("  %s %s (sudo)%s" % (r["path"], "put back" if text is not None else "taken away", (
                ": this factory's entry as it was; %s, registered since, kept as now (they run on the dispatcher put "
                "back too)" % ", ".join(others)) if others and text is not None else ""))
    for d in point["root_dirs"]:
        if os.path.isdir(d):
            held = _held(point, d)
            out.append("  %s kept (sudo): it holds the registry of %s" % (d, ", ".join(held)) if held
                       else "  %s taken away (sudo)" % d)
    out += ["  " + line for line in left_open(point, commit)]
    out.append("  %s taken away, once all of that is done" % folder)
    return out


def added_mail(point):
    had = point["mail_had"]
    now = _listing(point["mail"]) if os.path.isdir(point["mail"]) else {}
    return sorted((rel for rel in now if rel not in had), key=lambda r: (-r.count(os.sep), r))


def new_letters(point):
    """Every file under the mailboxes that the point did not have: the install's letters and any filed since."""
    had = point["mail_had"]
    now = _listing(point["mail"]) if os.path.isdir(point["mail"]) else {}
    return sorted(rel for rel, k in now.items() if k == "f" and rel not in had)


def read_stamp(folder):
    try:
        with open(os.path.join(folder, INSTALLED), encoding="utf-8") as h:
            stamp = json.load(h)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise RuntimeError("the install's end, %s, cannot be read (%s)" % (os.path.join(folder, INSTALLED), e))
    if not isinstance(stamp, dict):
        raise RuntimeError("the install's end, %s, is not a stamp" % os.path.join(folder, INSTALLED))
    return stamp


def losses(point, folder):
    """What going back loses since the install's end: [(kind, rel, words)], kind letter, page or record. [] when the
    install did not come to its end (no stamp)."""
    stamp = read_stamp(folder)
    if stamp is None:
        return []
    out = []
    had, filed = point["mail_had"], stamp.get("mail") or {}
    now = _listing(point["mail"]) if os.path.isdir(point["mail"]) else {}
    for rel in sorted(r for r, k in now.items() if k == "f" and r not in had and r not in filed):
        out.append(("letter", rel, "filed or moved since the install: kept in %s<date>/%s, outside the mailboxes"
                    % (KEPT, rel)))
    vault, then = point["vault"], stamp.get("vault_head")
    if point.get("vault_head") and then:
        record = os.path.join("Board", "record") + os.sep
        pages = stamp.get("pages") or {}
        loose = set(point.get("vault_untracked") or [])
        kept = _kept_in_vault(point)              # an agent's .claude/ in the vault: the point puts it back, not work
        seen, new = set(), set(r for r in _untracked(vault) if r not in loose)
        for rel in sorted(set(_modified(vault)) | new):
            if any(rel.startswith(k) for k in kept):
                continue
            path = os.path.join(vault, rel)
            if pages.get(rel, "-") == _sha(path):
                continue                           # as the install left it: not v20 work
            seen.add(rel)
            kind = "record" if rel.startswith(record) else "page"
            out.append((kind, rel, "%s since the install and not committed: lost" % (
                "made" if rel in new else "changed" if os.path.lexists(path) else "removed")))
        since = then
        try:                                       # a way back that stopped after its own vault commit: from there
            with open(os.path.join(folder, VAULT_BACK), encoding="utf-8") as h:
                since = h.read().strip() or then
        except FileNotFoundError:
            pass
        r = _git(vault, "diff", "--name-only", "-z", since, "HEAD")
        for rel in sorted(p for p in r.stdout.split("\0") if p and p not in seen and
                          not any(p.startswith(k) for k in kept)):
            kind = "record" if rel.startswith(record) else "page"
            out.append((kind, rel, "committed since the install: goes back to what it was before it; the vault's "
                                   "history keeps this"))
    for repo, heads in sorted((stamp.get("repos") or {}).items()):
        if not os.path.isdir(repo):
            continue
        r = _git(repo, "log", "--format=%H %s", "--branches", "HEAD", "--not", *heads, "--")
        for line in (r.stdout.splitlines() if r.returncode == 0 else []):
            sha, _, subject = line.partition(" ")
            out.append(("commit", "%s %s" % (repo, sha[:12]), "%s: made since the install; it stays in the "
                        "repository, but its order goes back on the board with the vault and is worked again on %s"
                        % (subject, point["from"])))
    return out


def _kept_in_vault(point):
    """-> the vault-relative prefixes of the trees the point keeps and puts back that lie inside the vault."""
    vault = os.path.realpath(point["vault"]) + os.sep
    out = []
    for s in point["saved"]:
        p = os.path.realpath(s["path"])
        if s["tree"] and p.startswith(vault):
            out.append(os.path.relpath(p, vault.rstrip(os.sep)) + os.sep)
    return out


def loss_token(lost):
    """Ten hex figures naming the list: it changes when the list does."""
    return hashlib.sha256("\n".join("%s %s" % (k, rel) for k, rel, _ in sorted(lost)).encode()).hexdigest()[:10]


def loss_lines(lost, folder):
    if not lost:
        return []
    out = ["lost since the install, by going back (%d):" % len(lost)]
    out += ["  %s %s: %s" % (k, rel, words) for k, rel, words in lost]
    out.append("to go back and accept that list: python3 %s --apply --accept-loss %s"
               % (os.path.join(folder, "back.py"), loss_token(lost)))
    return out


def keep_letters(point, folder, lost, out=print):
    """Move every letter the mailboxes did not have at the point out of them, to way-back-letters-<date>/ beside the
    point: never deleted (the second review of #48), whether the list names it or it is the install's own. -> the
    folder, or None when there were none."""
    letters = new_letters(point)
    since = len([1 for k, _, _ in lost if k == "letter"])
    if not letters:
        return None
    base = os.path.join(os.path.dirname(folder), KEPT + datetime.date.today().isoformat())
    mail = os.path.realpath(point["mail"])
    if os.path.realpath(base) == mail or os.path.realpath(base).startswith(mail + os.sep):
        raise RuntimeError("%s would be inside the mailboxes (%s): nothing was moved" % (base, point["mail"]))
    kept, n = base, 1
    while os.path.lexists(kept):
        n += 1
        kept = "%s-%d" % (base, n)
    for rel in letters:
        dest = os.path.join(kept, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(os.path.join(point["mail"], rel), dest)
    out("kept: %d letter%s the mailboxes did not have before the install (%d on the list), in %s" % (
        len(letters), "" if len(letters) == 1 else "s", since, kept))
    return kept


def sessions_up(point):
    up = []
    for s in point["sessions"]:
        try:
            r = subprocess.run(["tmux", "has-session", "-t", "=" + s], capture_output=True)
        except FileNotFoundError:
            return []
        if r.returncode == 0:
            up.append(s)
    return up


def sudo(argv, stdin=None):
    r = subprocess.run(["sudo"] + argv, input=stdin, text=True)
    if r.returncode != 0:
        raise RuntimeError("sudo %s failed (exit %d)" % (" ".join(argv), r.returncode))


WORK = ("repairs", "restarts", "lookout", "watch", "together")


def as_released(point, folder, out=print):
    """v2.0.0 (part 6, K1): the kit's files a repair changed or added since the install, off it before its checkout, which git
    refuses over them; kept beside the point as they were."""
    kit = point["kit"]
    listed = lambda *more: [f for f in _git(kit, "diff", "--no-renames", "--name-only", "-z", *more, "HEAD").stdout.split("\0") if f]   # noqa: E731
    new = listed("--cached", "--diff-filter=A")   # by `git add`: HEAD has none of them to put back
    files = [f for f in listed() if f not in new]
    repairs = _repairs_folder(point)
    try:
        with open(os.path.join(repairs or "", "record.json"), encoding="utf-8") as h:
            live = [r["proposal"] for r in json.load(h)["repairs"] if r.get("state") == "applied"]
    except (OSError, ValueError, KeyError, TypeError):
        live = []
    try:                                          # one stopped half way is on no record yet (repair.added_files)
        with open(os.path.join(repairs or "", "applying.json"), encoding="utf-8") as h:
            live.append(str(json.load(h)["repair"]))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    added = []
    for pid in live:
        try:
            with open(os.path.join(repairs, "kept", pid, "kept.json"), encoding="utf-8") as h:
                added += [e["rel"] for e in json.load(h) if e.get("copy") is None and os.path.isfile(os.path.join(kit, e["rel"]))]
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if not files and not added and not new:
        return
    added += [f for f in new if f not in added and os.path.lexists(os.path.join(kit, f))]
    kept = keep_beside(kit, files + added, folder)
    if files:
        r = _git(kit, "checkout", "--quiet", "HEAD", "--", *files)
        if r.returncode != 0:
            raise RuntimeError("the kit's changed files could not be put back to its release: %s" % r.stderr.strip())
    if new:
        r = _git(kit, "rm", "--quiet", "--cached", "--force", "--", *new)
        if r.returncode != 0:
            raise RuntimeError("the files added to the kit's index could not be taken out of it: %s" % r.stderr.strip())
    for rel in added:
        if _git(kit, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
            os.remove(os.path.join(kit, rel))
    out("kept: the kit's files changed since the install (%s), in %s" % (", ".join(files + added), kept))


def keep_beside(kit, rels, folder):
    """Copies of the kit's files in a folder of their own beside the point, which goes with it no more. -> that folder."""
    base = os.path.join(os.path.dirname(folder), KIT_KEPT + datetime.date.today().isoformat())
    kept, n = base, 1
    while os.path.lexists(kept):
        n += 1
        kept = "%s-%d" % (base, n)
    for rel in rels:
        if os.path.isfile(os.path.join(kit, rel)):
            os.makedirs(os.path.dirname(os.path.join(kept, rel)), exist_ok=True)
            shutil.copy2(os.path.join(kit, rel), os.path.join(kept, rel))
    return kept


def _repairs_folder(point):
    return os.path.join(point["tools"], "repair") if point.get("tools") else None


@contextlib.contextmanager
def kits_work_held(point):
    """v2.0.0 (part 6, K1): the locks of the kit's own work (bin/restarts.py's worker: a repair, a restart, the timer's look),
    so none of it writes the kit or starts anything while the way back restores it. -> whether all were got."""
    folder, held = _repairs_folder(point), []
    try:
        got = True
        if folder and os.path.isdir(folder):
            for kind in WORK:
                h = open(os.path.join(folder, kind + ".lock"), "a", encoding="utf-8")
                held.append(h)
                try:
                    fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except (BlockingIOError, PermissionError):
                    got = False
                except OSError:                   # a filesystem that takes no locks: gone on without, as agentup.lock does
                    pass
        yield got
    finally:
        for h in held:
            h.close()


def restore(point, folder, out=print, lost=()):
    keep_letters(point, folder, lost, out)       # first: every letter the point did not have leaves the mailboxes whole
    kit = point["kit"]
    as_released(point, folder, out)
    target, words = kit_target(point)
    r = _git(kit, "checkout", "--quiet", "--detach", target)
    if r.returncode != 0:
        raise RuntimeError("git checkout %s in %s failed: %s" % (target, kit, r.stderr.strip()))
    kit_head = _git(kit, "rev-parse", "HEAD").stdout.strip()  # read back: never say where it is from the point alone
    if kit_head != target:
        raise RuntimeError("the kit at %s is at %s after checking out %s (%s)" % (
            kit, kit_head[:12], target[:12], words))
    out("kit: at %s, %s" % (kit_head[:12], words))
    for s in point["saved"]:
        copy = os.path.join(folder, "files", s["copy"])
        if s["tree"]:
            put_back_tree(point, s["path"], copy)      # v21.1: the live devices and secrets stay as they are
        else:
            if s.get("aside") and os.path.isfile(s["path"]) and not filecmp.cmp(s["path"], copy, shallow=False):
                base = os.path.join(os.path.dirname(folder), os.path.basename(s["path"]) + ".undone")      # beside the point, as the
                aside, n = base, 1                                                        # letters are: the vault is put back too
                while os.path.lexists(aside):
                    n += 1
                    aside = "%s-%d" % (base, n)
                shutil.copy2(s["path"], aside)
                out("kept: %s as it was until now, in %s" % (s["path"], aside))
            shutil.copy2(copy, s["path"])
        out("put back: %s" % s["path"])
    for p in point["absent"]:
        if os.path.lexists(p):
            take_away(point, p)                        # v21.1: the live owner records under it kept
            out("taken away: %s" % p)
    if point.get("vault_head"):
        vault, head = point["vault"], point["vault_head"]
        added = _git(vault, "diff", "--name-only", "-z", "--diff-filter=A", head, "HEAD").stdout.split("\0")
        tree = _git(vault, "ls-tree", head)
        nothing = tree.returncode == 0 and not tree.stdout.strip()        # the vault's first commit: nothing to put back
        r = _git(vault, "checkout", head, "--", ".")
        if r.returncode != 0 and not nothing:
            raise RuntimeError("the vault's files at %s: %s" % (head[:12], r.stderr.strip()))
        had = set(point.get("vault_untracked") or [])
        kept = [a for a in added if a in had]          # there before the install, and put under git since: the owner's, and it stays
        if kept:
            _git(vault, "rm", "-q", "--cached", "--", *kept)
        added = [a for a in added if a and a not in had]
        if added:
            _git(vault, "rm", "-q", "-r", "--", *added)
        for rel in _untracked(vault):             # a page the install wrote and did not commit
            if rel not in had:
                os.remove(os.path.join(vault, rel))
        if _git(vault, "status", "--porcelain", "--untracked-files=no").stdout.strip():       # `commit -a` takes no untracked page
            r = _git(vault, "-c", "user.name=factory", "-c", "user.email=factory@localhost", "commit", "-q", "-a",
                     "-m", "way back: the vault as it was before the install of %s" % point["to"])
            if r.returncode != 0:
                raise RuntimeError("the vault's way-back commit: %s" % (r.stderr.strip() or r.stdout.strip()))
            with open(os.path.join(folder, VAULT_BACK), "w", encoding="utf-8") as h:   # a run again lists from here
                h.write(_git(vault, "rev-parse", "HEAD").stdout.strip() + "\n")
        for d in point.get("vault_dirty") or []:   # as the owner had them: changed, not committed
            path = os.path.join(vault, d["rel"])
            if d["copy"] is None:
                if os.path.lexists(path):
                    os.remove(path)
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                shutil.copy2(os.path.join(folder, "files", d["copy"]), path)
        out("vault: its files as at %s" % head[:12])
    for rel in added_mail(point):                # folders only, once empty: no mail file is ever deleted here
        p = os.path.join(point["mail"], rel)
        if os.path.isdir(p) and not os.path.islink(p) and not os.listdir(p):
            os.rmdir(p)
    for repo, hp in sorted(point["repos"].items()):
        if hp:
            _git(repo, "config", "core.hooksPath", hp)
        else:
            _git(repo, "config", "--unset", "core.hooksPath")
    for part in point["root"]:
        text, _ = _root_text(point, part)
        if _text(part["path"]) == text:
            continue
        if text is None:
            sudo(["rm", "-f", "--", part["path"]])
        else:
            sudo(["install", "-o", "root", "-g", "root", "-m", part["mode"] or "0644", "/dev/stdin",
                  part["path"]], stdin=text)
        out("put back (sudo): %s" % part["path"])
    for d in point["root_dirs"]:
        if os.path.isdir(d) and _held(point, d):
            out("kept (sudo): %s, for the registry of %s" % (d, ", ".join(_held(point, d))))
        elif os.path.isdir(d):
            sudo(["rm", "-rf", "--", d])
            out("taken away (sudo): %s" % d)
    shutil.rmtree(folder)
    for line in left_open(point, target):
        out(line)
    out("back at %s: factory.toml says %s and the kit is at %s; factory up starts it" % (
        point["from"], point["from"], _git(kit, "rev-parse", "HEAD").stdout.strip()[:12]))   # read back again


def claude_caller(proc="/proc", ps="ps"):
    """-> a line naming a Claude Code process among this process's parents, or None. Fails closed: parents that cannot
    be read at all are a reason too (the rulings of 2026-12-05: the way back is the owner's alone). The standard
    library's copy of fleetlib.claude_ancestor, as back.py runs without the kit."""
    def from_proc(pid):
        try:
            with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8", errors="replace") as h:
                text = h.read()
            comm, ppid = text[text.index("(") + 1:text.rindex(")")], int(text[text.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            return None
        try:
            with open(os.path.join(proc, str(pid), "cmdline"), "rb") as h:
                argv = [a.decode("utf-8", "replace") for a in h.read().split(b"\0") if a]
        except OSError:
            argv = []
        return ppid, comm, argv

    def from_ps(pid):
        try:
            r = subprocess.run([ps, "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
            a = subprocess.run([ps, "-o", "args=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
            ppid, comm = r.stdout.strip().split(None, 1)
            return int(ppid), comm, a.stdout.split()[:3]
        except (OSError, subprocess.SubprocessError, ValueError):
            return None

    read = from_proc
    first = read(os.getpid())
    if first is None:
        read = from_ps
        first = read(os.getpid())
    if first is None:
        return "this command's parents cannot be read (no %s, and `ps` did not answer)" % proc
    seen, current = {os.getpid()}, first[0]
    while current > 0 and current not in seen and len(seen) < 256:
        seen.add(current)
        e = read(current)
        if e is None:
            return None
        ppid, comm, argv = e
        names = {os.path.basename(comm or "")} | {os.path.basename(a) for a in argv[:2] if a}
        if "spacecode.py" in {os.path.basename(a) for a in argv[:3]}:              # v2.0.0: a space's own code, which the kit runs
            return "%s, process %d" % (" ".join(argv[:3]), current)
        if "claude" in names or any("@anthropic-ai/claude-code" in a for a in argv[:2]):
            return "%s, process %d" % (" ".join(argv[:2]) or comm, current)
        current = ppid
    return None


@contextlib.contextmanager
def _no_change(point):
    """v2.0.0 (part 2, K2): no change of version is made meanwhile. Yields whether that is so."""
    lock = point.get("versions_lock")
    if not lock or not os.path.isdir(os.path.dirname(lock)):
        yield True
        return
    with open(lock, "a") as h, open(os.path.join(os.path.dirname(lock), "merges"), "a") as m:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(m, fcntl.LOCK_EX | fcntl.LOCK_NB)              # and no merge is (bin/merging.py)
        except BlockingIOError:
            yield False
            return
        yield True


def main(argv):
    folder = os.path.dirname(os.path.abspath(__file__))
    argv = list(argv)
    accepted = None
    if "--accept-loss" in argv:
        i = argv.index("--accept-loss")
        accepted = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
    apply = "--apply" in argv
    if [a for a in argv if a != "--apply"] or (accepted is not None and not (apply and accepted)):
        print("usage: python3 %s [--apply [--accept-loss <token>]]" % os.path.join(folder, "back.py"), file=sys.stderr)
        return 2
    if "CLAUDECODE" in os.environ:
        print("way back: refused: CLAUDECODE is set: this runs only from the owner's own shell", file=sys.stderr)
        return 2
    found = claude_caller()
    if found:
        print("way back: refused: a Claude Code session (%s) is among this command's callers, or they cannot be read: "
              "this runs only from the owner's own shell; nothing was changed" % found, file=sys.stderr)
        return 2
    try:
        point = read_point(folder)
    except RuntimeError as e:
        print("way back: refused: %s" % e, file=sys.stderr)
        return 2
    if point is None:
        print("way back: refused: %s holds no point.json" % folder, file=sys.stderr)
        return 2
    if os.environ.get("FACTORY_REPAIR_TESTS") == os.path.realpath(str(point.get("config"))):
        print("way back: refused: a repair's tests run it: this runs only from the owner's own shell", file=sys.stderr)
        return 2
    up = sessions_up(point)
    if up:
        print("way back: refused: %s %s up: factory down first; nothing was changed" % (
            ", ".join(up), "is" if len(up) == 1 else "are"), file=sys.stderr)
        return 2
    problems = owner_problems(point, folder)       # v21.1: before anything changes, the dry run too
    if problems:
        print("way back: refused: the monitor's owner records (its devices and secrets) could not be kept where they "
              "are; nothing was changed:", file=sys.stderr)
        for line in problems:
            print("  " + line, file=sys.stderr)
        return 2
    if not apply:
        return _go(point, folder, False, accepted)
    with _no_change(point) as mine:                # from before what it loses is read
        if not mine:
            print("way back: refused: a change of version is being made in the background, and would write over what is put back: "
                  "run this again once it has ended (`factory versions` says); nothing was changed", file=sys.stderr)
            return 2
        return _go(point, folder, True, accepted)


def _go(point, folder, apply, accepted):
    try:
        lost = losses(point, folder)
    except RuntimeError as e:
        print("way back: refused: %s; nothing was changed" % e, file=sys.stderr)
        return 2
    for line in plan(point, folder) + loss_lines(lost, folder):
        print(line)
    token = loss_token(lost)
    if not apply:
        print("(a dry run: nothing was changed; %s)" % (
            "--apply --accept-loss %s goes back and accepts the list" % token if lost else "--apply goes back"))
        return 0
    if (lost or accepted is not None) and accepted != token:
        print("way back: refused: going back loses what is listed above, and %s: nothing was changed. Read the list; "
              "to accept it, run python3 %s --apply --accept-loss %s" % (
                  "no --accept-loss was given" if accepted is None else
                  "--accept-loss %s does not name it (the list has changed, or the token is not its own)" % accepted,
                  os.path.join(folder, "back.py"), token), file=sys.stderr)
        return 2
    try:
        with kits_work_held(point) as got:
            if not got:
                print("way back: refused: the kit is at work on a repair, a restart (factory repair status) or a step of the list (factory step), or its watcher runs (factory down): nothing was "
                      "changed; run this again in a few minutes", file=sys.stderr)
                return 2
            restore(point, folder, lost=lost)
    except Exception as e:
        print("way back: error: %s: %s; what is done is said above, and running it again goes on" % (
            type(e).__name__, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
