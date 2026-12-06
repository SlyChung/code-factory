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
(the install's commits stay in its history), takes away the letters, folders and files the install added, checks the
kit out at its old commit, and removes the point: the factory starts on its old release. Without --apply it says what
it would do. It refuses while any agent's session runs (factory down first) and inside a Claude Code session.

The owner's rulings of 2026-12-05 (#48): the way back is allowed after v20 work exists, with a list and an explicit
acceptance. An install that finishes stamps its end (`installed.json`: the letters, the vault's commit and its pages not
committed, as they stood). From then on the dry run and the real run both list what going back loses since that end:
each letter filed or moved, each vault page not committed (changed or new), each board record changed, each page
committed. The list has a token, ten hex figures of its digest, which changes when the list does; --apply goes back only
with `--accept-loss <that token>`, and refuses without it, changing nothing. The letters on the list are never deleted:
they move, under their mailbox's path, to `way-back-letters-<date>/` beside factory.toml, outside the mailboxes, before
anything else is done. A run stopped part way has no end stamped, so nothing of v20 work can be on it, and --apply
alone goes back.

The point is kept after an install that finishes: the board's conversion keeps what it replaced until `factory verify`
has passed and the owner takes it away (`factory apply kit forget`). Nothing in the monitor's history is in it or
touched by it: the ledger's repair stays a command the owner runs. The install refuses a new release while a point
from another is kept.
"""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

NAME = "way-back"
INSTALLED = "installed.json"               # the install's end, stamped (the rulings of 2026-12-05)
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


def make_point(config, release, kit, repos, root_files, root_dirs, hooks_path_of):
    """Write the restore point unless one for this release is kept already (a run stopped part way, run again, keeps the
    first). Refused when one from another install is kept. -> (folder, made now)."""
    folder = point_dir(config)
    old = read_point(folder)
    if old is not None:
        if old.get("to") != release:
            raise RuntimeError("a way back from the install of %s is kept at %s: go back with `%s`, or take it away "
                               "with `factory apply kit forget` once that install's `factory verify` has passed"
                               % (old.get("to"), folder, command(folder)))
        return folder, False
    tmp = folder + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "files"))
    saved, absent, n = [], [], 0

    def keep(path, tree):
        nonlocal n
        if not os.path.lexists(path):
            absent.append(path)
            return
        n += 1
        copy = os.path.join(tmp, "files", str(n))
        if tree:
            shutil.copytree(path, copy, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(path, copy)
        saved.append({"path": path, "copy": str(n), "tree": tree})

    keep(config.path, False)
    keep(config.at_root(config.layout["tools_dir"]), True)
    # v19.6 (K1), carried by V20 (A5): the pace's record, where an install crossing v19.6 takes its anchor
    keep(os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "pace.json"), False)
    for stem, a in sorted(config.agents.items()):
        d = config.at_root(a["dir"])
        if not os.path.isdir(d):
            absent.append(d)
            continue
        keep(os.path.join(d, "CLAUDE.md"), False)
        keep(os.path.join(d, ".claude"), True)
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
    branch = _git(kit, "symbolic-ref", "-q", "--short", "HEAD")
    point = {
        "made": time.time(), "from": config.kit_release, "to": release, "config": config.path,
        "kit": kit, "kit_commit": _git(kit, "rev-parse", "HEAD").stdout.strip(),
        "kit_branch": branch.stdout.strip() if branch.returncode == 0 else None,
        "vault": vault, "vault_head": vault_head, "mail": mail, "mail_had": _listing(mail),
        "vault_untracked": _untracked(vault) if vault_head else [], "vault_dirty": vault_dirty,
        "repos": {r: hooks_path_of(r) for r, _ in repos},
        "root": [{"path": p, "mode": mode, "text": _text(p)} for p, mode in root_files],
        "root_dirs": [d for d in root_dirs if not os.path.isdir(d)],
        "saved": saved, "absent": absent,
        "sessions": sorted(config.session(s) for s in config.agents),
    }
    with open(os.path.join(tmp, "point.json"), "w", encoding="utf-8") as h:
        json.dump(point, h, indent=1, sort_keys=True)
    shutil.copyfile(os.path.abspath(__file__), os.path.join(tmp, "back.py"))
    os.replace(tmp, folder)                       # whole or not at all
    return folder, True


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
             "vault_head": head, "pages": pages}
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

def plan(point, folder):
    out = ["go back from the install of %s to %s:" % (point["to"], point["from"])]
    out.append("  the kit checked out at %s%s" % (point["kit_commit"][:12], (" (%s)" % point["kit_branch"])
                                                   if point.get("kit_branch") else ""))
    for s in point["saved"]:
        out.append("  %s put back as it was" % s["path"])
    for p in point["absent"]:
        if os.path.lexists(p):
            out.append("  %s taken away: the install made it" % p)
    if point.get("vault_head"):
        out.append("  the vault's files as at its commit %s, committed (its history keeps the install's)"
                   % point["vault_head"][:12])
    added = added_mail(point)
    if added:
        out.append("  %d letter%s or folder%s the install added to %s taken away" % (
            len(added), "" if len(added) == 1 else "s", "" if len(added) == 1 else "s", point["mail"]))
    for repo, hp in sorted(point["repos"].items()):
        out.append("  %s: core.hooksPath %s" % (repo, hp or "unset"))
    for r in point["root"]:
        if _text(r["path"]) != r["text"]:
            out.append("  %s %s (sudo)" % (r["path"], "put back" if r["text"] is not None else "taken away"))
    for d in point["root_dirs"]:
        if os.path.isdir(d):
            out.append("  %s taken away (sudo)" % d)
    out.append("  %s taken away, once all of that is done" % folder)
    return out


def added_mail(point):
    had = point["mail_had"]
    now = _listing(point["mail"]) if os.path.isdir(point["mail"]) else {}
    return sorted((rel for rel in now if rel not in had), key=lambda r: (-r.count(os.sep), r))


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
        seen, new = set(), set(r for r in _untracked(vault) if r not in loose)
        for rel in sorted(set(_modified(vault)) | new):
            path = os.path.join(vault, rel)
            if pages.get(rel, "-") == _sha(path):
                continue                           # as the install left it: not v20 work
            seen.add(rel)
            kind = "record" if rel.startswith(record) else "page"
            out.append((kind, rel, "%s since the install and not committed: lost" % (
                "made" if rel in new else "changed" if os.path.lexists(path) else "removed")))
        r = _git(vault, "diff", "--name-only", "-z", then, "HEAD")
        for rel in sorted(p for p in r.stdout.split("\0") if p and p not in seen):
            kind = "record" if rel.startswith(record) else "page"
            out.append((kind, rel, "committed since the install: goes back to what it was before it; the vault's "
                                   "history keeps this"))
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
    """Move the letters on the list out of the mailboxes, to way-back-letters-<date>/ beside the point: never deleted.
    -> the folder, or None when there were none."""
    letters = [rel for k, rel, _ in lost if k == "letter"]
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
    out("kept: %d letter%s filed since the install, in %s" % (len(letters), "" if len(letters) == 1 else "s", kept))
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


def restore(point, folder, out=print, lost=()):
    keep_letters(point, folder, lost, out)       # first: the letters filed since the install leave the mailboxes whole
    kit = point["kit"]
    target = point["kit_branch"] or point["kit_commit"]
    r = _git(kit, "checkout", "--quiet", *([] if point["kit_branch"] else ["--detach"]), target)
    if r.returncode != 0:
        raise RuntimeError("git checkout %s in %s failed: %s" % (target, kit, r.stderr.strip()))
    out("kit: at %s" % point["kit_commit"][:12])
    for s in point["saved"]:
        copy = os.path.join(folder, "files", s["copy"])
        if s["tree"]:
            if os.path.lexists(s["path"]):
                shutil.rmtree(s["path"])
            shutil.copytree(copy, s["path"], symlinks=True)
        else:
            shutil.copy2(copy, s["path"])
        out("put back: %s" % s["path"])
    for p in point["absent"]:
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
            out("taken away: %s" % p)
        elif os.path.lexists(p):
            os.remove(p)
            out("taken away: %s" % p)
    if point.get("vault_head"):
        vault, head = point["vault"], point["vault_head"]
        added = _git(vault, "diff", "--name-only", "--diff-filter=A", head, "HEAD").stdout.split("\n")
        r = _git(vault, "checkout", head, "--", ".")
        if r.returncode != 0:
            raise RuntimeError("the vault's files at %s: %s" % (head[:12], r.stderr.strip()))
        added = [a for a in added if a]
        if added:
            _git(vault, "rm", "-q", "-r", "--", *added)
        had = set(point.get("vault_untracked") or [])
        for rel in _untracked(vault):             # a page the install wrote and did not commit
            if rel not in had:
                os.remove(os.path.join(vault, rel))
        if _git(vault, "status", "--porcelain").stdout.strip():
            r = _git(vault, "-c", "user.name=factory", "-c", "user.email=factory@localhost", "commit", "-q", "-a",
                     "-m", "way back: the vault as it was before the install of %s" % point["to"])
            if r.returncode != 0:
                raise RuntimeError("the vault's way-back commit: %s" % (r.stderr.strip() or r.stdout.strip()))
        for d in point.get("vault_dirty") or []:   # as the owner had them: changed, not committed
            path = os.path.join(vault, d["rel"])
            if d["copy"] is None:
                if os.path.lexists(path):
                    os.remove(path)
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                shutil.copy2(os.path.join(folder, "files", d["copy"]), path)
        out("vault: its files as at %s" % head[:12])
    for rel in added_mail(point):
        p = os.path.join(point["mail"], rel)
        if os.path.isdir(p) and not os.path.islink(p):
            if not os.listdir(p):
                os.rmdir(p)
        elif os.path.lexists(p):
            os.remove(p)
    for repo, hp in sorted(point["repos"].items()):
        if hp:
            _git(repo, "config", "core.hooksPath", hp)
        else:
            _git(repo, "config", "--unset", "core.hooksPath")
    for part in point["root"]:
        if _text(part["path"]) == part["text"]:
            continue
        if part["text"] is None:
            sudo(["rm", "-f", "--", part["path"]])
        else:
            sudo(["install", "-o", "root", "-g", "root", "-m", part["mode"], "/dev/stdin", part["path"]],
                 stdin=part["text"])
        out("put back (sudo): %s" % part["path"])
    for d in point["root_dirs"]:
        if os.path.isdir(d):
            sudo(["rm", "-rf", "--", d])
            out("taken away (sudo): %s" % d)
    shutil.rmtree(folder)
    out("back at %s: factory.toml says %s and the kit is at %s; factory up starts it" % (
        point["from"], point["from"], point["kit_commit"][:12]))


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
            return int(ppid), comm, a.stdout.split()[:2]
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
        if "claude" in names or any("@anthropic-ai/claude-code" in a for a in argv[:2]):
            return "%s, process %d" % (" ".join(argv[:2]) or comm, current)
        current = ppid
    return None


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
    up = sessions_up(point)
    if up:
        print("way back: refused: %s %s up: factory down first; nothing was changed" % (
            ", ".join(up), "is" if len(up) == 1 else "are"), file=sys.stderr)
        return 2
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
        restore(point, folder, lost=lost)
    except Exception as e:
        print("way back: error: %s: %s; what is done is said above, and running it again goes on" % (
            type(e).__name__, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
