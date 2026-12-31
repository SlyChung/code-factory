#!/usr/bin/env python3
"""repair.py -- v20.5: the millwright may repair the installed kit, inside a window the owner opens. Standard library
only. `factory repair <command>`:

  file --fault "<one line>" --diff <file> --test <kit path>... --undo "<how>" [--letter <issues letter>]
          the millwright's (or the owner's): a proposal, filed with the digest of its diff. Its test is run on a
          throwaway copy of the installed kit, before and after the diff: it must fail before and pass after. A diff
          touching anything no window may hold is refused, naming the file: that fix is reported, not made.
  show <proposal>       the fault in one line, the files, the diff, the tests' result, the digest
  scout "<what is broken>"
          the owner's: a letter in `issues` asking the millwright why; it is an order on its list
  open <proposal> [--minutes N]
          the owner's alone: a repair window for that proposal, by its digest, its files exactly, for N minutes
          (repair.window_minutes, 60). One at a time; never beside an update window, never under a halt. The
          millwright is given its order (a letter in issues, or its session's first prompt; when the kit cannot type
          into its session, the session is started again with the order as its first prompt)
  apply <proposal>      the millwright's: the filed diff, only while its window is open and only if the digest is the
                        window's; the replaced files kept, the result read back, the proposal's tests run on the kit
  report <proposal> --seen "<what the real factory showed after>"
                        the millwright's: its report, a letter asking `a fix in the kit` in issues/waiting/ with the
                        diff verbatim, the digest and the tests; the window closes, and its lines say what to restart
  close                 the owner's: the window closes (a diff half applied is put back)
  undo <proposal>       the owner's: the kept files back
  status                the installed release, every repair on it, and every file of the kit that differs from its
                        release with no repair on record

What the millwright never does is in its charter: it edits no kit file by hand (the fence refuses every write to the
installed kit, by any agent), asks for no window to be widened, and routes around no refusal. Everything here lives in
<tools_dir>/repair/, the owner's folder, written by these commands alone.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

WINDOW_MINUTES = 60            # repair.window_minutes: a repair window's time limit, by default
TEST_TIMEOUT = 900             # a proposal's tests, on a throwaway copy or the installed kit, at most this long

# What no window may list (K2): changed only by a release. A path of the kit, or a folder of it ending in /.
NEVER = (
    ("hooks/", "the fence, the read hook, their scanner and every other hook"),
    ("agents/", "the charters and every agent's rules"),
    ("method/", "the method pages and the foundations"),
    ("mail/", "the mail protocol and its templates"),
    ("upgrades/", "a release's manifests"),
    ("bin/repair.py", "the code that opens, checks and closes a repair window"),
    ("bin/fleetlib.py", "the code that tells the owner from an agent, which guards the window"),
    ("bin/factorycli.py", "the `factory` command, which routes the window's commands"),
    ("bin/factory", "the `factory` command"),
    ("bin/fleetkit.py", "the installer"),
    ("bin/fleet-apply", "the installer"),
    ("install.sh", "the installer"),
    ("bin/wayback.py", "the way back"),
    ("bin/halt.py", "the halt"),
    ("CLAUDE.md", "the kit's own rules"),
    (".git/", "the kit's history"),
)


class Refused(Exception):
    pass


def lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- where things are

def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "repair"))


def window_path(config):
    return os.path.join(folder(config), "window.json")


def record_path(config):
    return os.path.join(folder(config), "record.json")


def proposal_path(config, pid, ext="json"):
    return os.path.join(folder(config), "proposals", "%s.%s" % (pid, ext))


def kept_dir(config, pid):
    return os.path.join(folder(config), "kept", pid)


def minutes_default(config):
    r = getattr(config, "repair", None) or {}
    try:
        m = float(r.get("window_minutes", WINDOW_MINUTES))
    except (TypeError, ValueError):
        m = WINDOW_MINUTES
    return m if m > 0 else WINDOW_MINUTES


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as h:
            return json.load(h)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp.", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump(data, h, indent=1, sort_keys=True)
        h.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def sha(path):
    try:
        with open(path, "rb") as h:
            return hashlib.sha256(h.read()).hexdigest()
    except OSError:
        return None


def digest_of(diff_bytes):
    return hashlib.sha256(diff_bytes).hexdigest()[:16]


# ---------------------------------------------------------------- the diff

def diff_files(text):
    """The kit-relative paths a unified diff touches, in order. Refused: an absolute path, or one that climbs out."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^(?:---|\+\+\+) (\S+)", line)
        if not m:
            m2 = re.match(r"^diff --git a/(\S+) b/(\S+)$", line)
            names = [m2.group(1), m2.group(2)] if m2 else []
        else:
            names = [m.group(1)]
        for n in names:
            if n == "/dev/null":
                continue
            if n.startswith(("a/", "b/")):
                n = n[2:]
            norm = os.path.normpath(n)
            if os.path.isabs(n) or norm.startswith("..") or norm == ".":
                raise Refused("the diff names %s, which is not a path inside the kit" % n)
            if norm not in out:
                out.append(norm)
    if not out:
        raise Refused("the diff names no file")
    return out


def never(rel, kit=KIT):
    """Why no window may list this kit path, or None."""
    rel = os.path.normpath(rel)
    for pat, why in NEVER:
        if (pat.endswith("/") and (rel + "/").startswith(pat)) or rel == pat:
            return why
    if os.path.basename(rel) == "factory.toml":
        return "a factory's settings"
    path = os.path.join(kit, rel)
    try:
        if os.lstat(path).st_uid == 0 and os.geteuid() != 0:
            return "a root-owned file"
    except OSError:
        pass
    probe = os.path.dirname(path)
    while probe.startswith(kit) and not os.path.isdir(probe):
        probe = os.path.dirname(probe)
    try:
        if os.stat(probe).st_uid == 0 and os.geteuid() != 0:
            return "inside a root-owned folder"
    except OSError:
        pass
    return None


def refuse_never(files, kit=KIT):
    for rel in files:
        why = never(rel, kit)
        if why:
            raise Refused("%s is %s: no repair window may hold it; it changes only by a release, so the fix is "
                          "reported, not made" % (rel, why))


def git_apply(cwd, diff_path, check=False):
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.abspath(cwd)))
    args = ["git", "apply"] + (["--check"] if check else []) + [diff_path]
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env)


def throwaway(kit=KIT):
    """A copy of the installed kit, its history left out. -> its folder (the caller removes the parent)."""
    top = tempfile.mkdtemp(prefix="repair-")
    dst = os.path.join(top, "kit")
    shutil.copytree(kit, dst, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    return dst


def run_tests(cwd, tests):
    """-> (exit code, the last lines of the output)."""
    try:
        # -B: a fix that keeps a file's size, made in the same second, would otherwise run the cached bytecode
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-B", "-m", "unittest"] + list(tests), cwd=cwd, capture_output=True,
                           text=True, timeout=TEST_TIMEOUT, env=env)
        tail = [ln for ln in (r.stdout + r.stderr).strip().splitlines() if ln.strip()][-3:]
        return r.returncode, " / ".join(tail)
    except subprocess.TimeoutExpired:
        return 124, "timed out after %d s" % TEST_TIMEOUT


# ---------------------------------------------------------------- proposals

def next_id(config):
    d = os.path.dirname(proposal_path(config, "p0"))
    try:
        names = os.listdir(d)
    except OSError:
        names = []
    nums = [int(m.group(1)) for m in (re.match(r"^p(\d+)\.json$", n) for n in names) if m]
    return "p%d" % (max(nums) + 1 if nums else 1)


def load(config, pid):
    if not isinstance(pid, str) or not re.match(r"^p\d+$", pid):
        raise Refused("%r is not a proposal's name (p1, p2, ...)" % (pid,))
    p = read_json(proposal_path(config, pid), None)
    if not isinstance(p, dict):
        raise Refused("no proposal %s is filed (factory repair status lists them)" % pid)
    try:
        with open(proposal_path(config, pid, "diff"), "rb") as h:
            raw = h.read()
    except OSError:
        raise Refused("proposal %s has no diff on file" % pid)
    if digest_of(raw) != p.get("digest"):
        raise Refused("proposal %s's diff on file is not the one filed: its digest is %s, the proposal's %s"
                      % (pid, digest_of(raw), p.get("digest")))
    p["diff_text"] = raw.decode("utf-8", "replace")
    return p


def file_proposal(config, fault, diff_path, tests, undo, letter=None, by="owner", now=None, kit=KIT):
    """K1: a proposal filed with the digest of its diff, its test failing before it and passing after it on a throwaway
    copy of the installed kit. -> the proposal."""
    now = time.time() if now is None else now
    if not fault or "\n" in fault:
        raise Refused("--fault is the fault in one line")
    if not tests:
        raise Refused("--test names the test that fails before the fix and passes after it (a kit path)")
    if not undo:
        raise Refused("--undo says how to undo it")
    try:
        with open(diff_path, "rb") as h:
            raw = h.read()
    except OSError as e:
        raise Refused("the diff %s cannot be read (%s)" % (diff_path, e))
    files = diff_files(raw.decode("utf-8", "replace"))
    refuse_never(files, kit)
    for t in tests:
        n = os.path.normpath(t)
        if os.path.isabs(t) or n.startswith(".."):
            raise Refused("--test %s is not a path inside the kit" % t)
    copy = throwaway(kit)
    try:
        before = run_tests(copy, tests)
        tmp_diff = os.path.join(os.path.dirname(copy), "fix.diff")
        with open(tmp_diff, "wb") as h:
            h.write(raw)
        applied = git_apply(copy, tmp_diff)
        if applied.returncode != 0:
            raise Refused("the diff does not apply to the installed kit: %s" % applied.stderr.strip()[:400])
        after = run_tests(copy, tests)
    finally:
        shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
    if before[0] == 0:
        raise Refused("the test passes before the fix (%s): it does not show the fault" % before[1])
    if after[0] != 0:
        raise Refused("the test still fails after the fix (%s)" % after[1])
    pid = next_id(config)
    p = {"id": pid, "fault": fault, "files": files, "digest": digest_of(raw), "tests": list(tests),
         "before": {"exit": before[0], "said": before[1]}, "after": {"exit": after[0], "said": after[1]},
         "undo": undo, "letter": letter, "by": by, "filed_at": now, "release": release_of(config)}
    os.makedirs(os.path.dirname(proposal_path(config, pid)), exist_ok=True)
    with open(proposal_path(config, pid, "diff"), "wb") as h:
        h.write(raw)
    write_json(proposal_path(config, pid), p)
    return p


def show_lines(p):
    return ["proposal %s: %s" % (p["id"], p["fault"]),
            "files: %s" % ", ".join(p["files"]),
            "digest: %s" % p["digest"],
            "tests (%s): failed before (exit %s: %s); passed after (%s)" % (
                ", ".join(p["tests"]), p["before"]["exit"], p["before"]["said"], p["after"]["said"]),
            "undo: %s" % p["undo"],
            "filed by %s on %s, against %s" % (p.get("by"), stamp(p.get("filed_at")), p.get("release")),
            "", p["diff_text"].rstrip("\n")]


def stamp(t):
    try:
        return datetime.datetime.fromtimestamp(float(t)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def release_of(config):
    return getattr(config, "kit_release", None)


# ---------------------------------------------------------------- the window

def window(config):
    w = read_json(window_path(config), None)
    return w if isinstance(w, dict) else None


def open_window(config, pid, minutes=None, now=None, update_window_open=None, kit=KIT):
    """K2: the owner's. -> the window."""
    import halt
    now = time.time() if now is None else now
    sweep(config, now, kit=kit)
    refused = halt.door(config)
    if refused:
        raise Refused("no repair window opens under a halt: %s" % refused)
    if update_window_open is None:
        import fleetkit
        update_window_open = fleetkit.open_window(config) is not None and fleetkit.open_window(config)[3] > now
    if update_window_open:
        raise Refused("an update window is open: no repair window opens beside it (factory verify closes it)")
    w = window(config)
    if w and float(w.get("expires_at") or 0) > now:
        raise Refused("a repair window is open already, for %s until %s: one at a time" % (
            w.get("proposal"), stamp(w.get("expires_at"))))
    p = load(config, pid)
    refuse_never(p["files"], kit)
    minutes = minutes_default(config) if minutes is None else minutes
    if not 1 <= minutes <= 480:
        raise Refused("--minutes is from 1 to 480")
    w = {"proposal": pid, "digest": p["digest"], "files": list(p["files"]), "opened_at": now,
         "expires_at": now + minutes * 60, "state": "open"}
    write_json(window_path(config), w)
    return w


def window_for(config, pid, now):
    w = window(config)
    if not w or float(w.get("expires_at") or 0) <= now:
        raise Refused("no repair window is open%s: only the owner opens one (factory repair open %s)" % (
            " (the last one has expired)" if w else "", pid))
    if w.get("proposal") != pid:
        raise Refused("the repair window open is for %s, not %s" % (w.get("proposal"), pid))
    return w


def keep(config, pid, files, kit=KIT):
    d = kept_dir(config, pid)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "files"))
    entries = []
    for n, rel in enumerate(files):
        src = os.path.join(kit, rel)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(d, "files", str(n)))
            entries.append({"rel": rel, "copy": str(n)})
        else:
            entries.append({"rel": rel, "copy": None})
    write_json(os.path.join(d, "kept.json"), entries)
    return entries


def put_back(config, pid, kit=KIT):
    """The kept files back where they were. -> the paths put back."""
    d = kept_dir(config, pid)
    entries = read_json(os.path.join(d, "kept.json"), None)
    if not isinstance(entries, list):
        raise Refused("nothing of %s is kept (%s)" % (pid, d))
    out = []
    for e in entries:
        dst = os.path.join(kit, e["rel"])
        if e.get("copy") is None:
            if os.path.lexists(dst):
                os.remove(dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(d, "files", e["copy"]), dst)
        out.append(e["rel"])
    return out


def apply(config, pid, now=None, kit=KIT, by="millwright"):
    """K3: the filed diff, and nothing else, only if its digest is the window's. -> lines to print."""
    now = time.time() if now is None else now
    sweep(config, now, kit=kit)
    w = window_for(config, pid, now)
    if w.get("state") != "open":
        raise Refused("%s is %s in this window already" % (pid, w.get("state")))
    p = load(config, pid)
    if p["digest"] != w.get("digest"):
        raise Refused("proposal %s's digest is %s, the window's %s: only the diff the owner read goes in" % (
            pid, p["digest"], w.get("digest")))
    if sorted(p["files"]) != sorted(w.get("files") or []):
        raise Refused("the diff's files are not the window's")
    refuse_never(p["files"], kit)
    diff_file = proposal_path(config, pid, "diff")
    check = git_apply(kit, diff_file, check=True)
    if check.returncode != 0:
        raise Refused("the diff does not apply to the installed kit now: %s" % check.stderr.strip()[:400])
    # what each file must read after: the diff applied to a copy of just those files
    top = tempfile.mkdtemp(prefix="repair-expect-")
    try:
        for rel in p["files"]:
            if os.path.isfile(os.path.join(kit, rel)):
                os.makedirs(os.path.dirname(os.path.join(top, rel)), exist_ok=True)
                shutil.copy2(os.path.join(kit, rel), os.path.join(top, rel))
        r = git_apply(top, diff_file)
        if r.returncode != 0:
            raise Refused("the diff does not apply to a copy of its files: %s" % r.stderr.strip()[:400])
        expect = {rel: sha(os.path.join(top, rel)) for rel in p["files"]}
    finally:
        shutil.rmtree(top, ignore_errors=True)
    keep(config, pid, p["files"], kit)
    w["state"] = "applying"
    write_json(window_path(config), w)
    r = git_apply(kit, diff_file)
    wrong = [rel for rel in p["files"] if sha(os.path.join(kit, rel)) != expect[rel]]
    if r.returncode != 0 or wrong:
        put_back(config, pid, kit)
        w["state"] = "open"
        write_json(window_path(config), w)
        raise lib().Failed("the diff did not read back (%s): the kept files are back" % (
            ", ".join(wrong) or r.stderr.strip()[:300]))
    code, said = run_tests(kit, p["tests"])
    rec = read_json(record_path(config), {"repairs": []})
    rec.setdefault("repairs", []).append({
        "proposal": pid, "digest": p["digest"], "fault": p["fault"], "at": now, "by": by,
        "release": release_of(config), "files": [{"rel": rel, "sha": expect[rel]} for rel in p["files"]],
        "tests": {"exit": code, "said": said}, "state": "applied"})
    write_json(record_path(config), rec)
    w["state"] = "applied"
    w["tests"] = {"exit": code, "said": said}
    write_json(window_path(config), w)
    return ["applied %s (digest %s): %s read back; the replaced files are kept at %s" % (
        pid, p["digest"], ", ".join(p["files"]), kept_dir(config, pid)),
        "its tests on the installed kit: %s (exit %d: %s)" % ("passed" if code == 0 else "FAILED", code, said),
        "now check the fault on the real factory, then: factory repair report %s --seen \"<what you saw>\"" % pid]


def restart_lines(files):
    """What the owner restarts for a change to these kit files: nothing here restarts anything."""
    out = []
    if any(f.startswith("monitor/") for f in files):
        out.append("the monitor: factory monitor restart (or factory down, factory up)")
    if any(f.startswith("factory_mcp/") for f in files):
        out.append("the factory's MCP server: factory down, factory up")
    if any(f.startswith("bin/") for f in files):
        out.append("the watcher, the monitor and the factory's MCP server, which all run the kit's bin/ code: factory down, factory up")
    return out or ["nothing runs these files as a service: the next command that reads them reads the new ones"]


def report(config, pid, seen, stem, now=None, kit=KIT):
    """K5: the millwright's report, filed by the kit into issues/waiting/ asking `a fix in the kit`; the window
    closes. -> (letter path, lines)."""
    now = time.time() if now is None else now
    if not seen:
        raise Refused("--seen says what the real factory showed after the fix")
    w = window_for(config, pid, now)
    if w.get("state") != "applied":
        raise Refused("%s is not applied in this window (it is %s): factory repair apply %s first" % (
            pid, w.get("state"), pid))
    p = load(config, pid)
    tests = w.get("tests") or {}
    body = "\n".join([
        "A repair the owner blessed, applied to the installed kit inside a repair window. It is on this factory only:",
        "the kit's repository gets it only through a design session and a release, which should say it carries",
        "proposal `%s` (`closes`)." % pid, "",
        "- **Fault:** %s" % p["fault"],
        "- **Release:** %s" % p.get("release"),
        "- **Files:** %s" % ", ".join(p["files"]),
        "- **Digest:** %s" % p["digest"],
        "- **Tests:** %s; failed before on a throwaway copy (exit %s: %s), passed after (%s); on the installed kit "
        "after applying: exit %s (%s)" % (", ".join(p["tests"]), p["before"]["exit"], p["before"]["said"],
                                          p["after"]["said"], tests.get("exit"), tests.get("said")),
        "- **Seen on the real factory after:** %s" % seen,
        "- **Undo:** %s (the owner: `factory repair undo %s`)" % (p["undo"], pid), "",
        "The diff, verbatim:", "", "```diff", p["diff_text"].rstrip("\n"), "```"])
    import fleetagent
    path = fleetagent.file_letter(config, os.path.join("issues", "waiting"), "repair-%s" % pid,
                                  "Repair %s: %s" % (pid, p["fault"]), "a fix in the kit", body, next_free=True,
                                  sender=stem)
    rec = read_json(record_path(config), {"repairs": []})
    for r in rec.get("repairs") or []:
        if r.get("proposal") == pid and r.get("state") == "applied":
            r["report"] = os.path.basename(path)
    write_json(record_path(config), rec)
    os.remove(window_path(config))
    return path, ["reported: %s" % path, "the repair window is closed. To restart, for the owner: " +
                  "; ".join(restart_lines(p["files"]))]


def close(config, now=None, kit=KIT, why="closed by the owner"):
    """The window closes; a diff half applied (`applying`) is put back. -> lines."""
    w = window(config)
    if not w:
        return ["no repair window is open"]
    out = []
    if w.get("state") == "applying":
        out.append("%s was half applied: put back %s" % (w.get("proposal"), ", ".join(put_back(config, w["proposal"],
                                                                                            kit))))
    try:
        os.remove(window_path(config))
    except OSError:
        pass
    out.append("the repair window for %s is closed (%s)" % (w.get("proposal"), why))
    return out


def sweep(config, now=None, kit=KIT):
    """A window past its time limit closes, putting a half-applied diff back. -> lines (none when nothing closed)."""
    now = time.time() if now is None else now
    w = window(config)
    if w and float(w.get("expires_at") or 0) <= now:
        return close(config, now, kit, why="its time limit")
    return []


def undo(config, pid, now=None, kit=KIT):
    """K4: the owner's: the kept files of a repair back."""
    now = time.time() if now is None else now
    rec = read_json(record_path(config), {"repairs": []})
    live = [r for r in rec.get("repairs") or [] if r.get("proposal") == pid and r.get("state") == "applied"]
    if not live:
        raise Refused("no repair %s is on record (factory repair status lists them)" % pid)
    w = window(config)
    if w and w.get("proposal") == pid:
        close(config, now, kit, why="undone")
    back = put_back(config, pid, kit)
    for r in live:
        r["state"], r["undone_at"] = "undone", now
    write_json(record_path(config), rec)
    return ["undone %s: %s are the release's again" % (pid, ", ".join(back))]


# ---------------------------------------------------------------- what differs from the release

def repairs(config):
    """The repairs on record and still in place."""
    rec = read_json(record_path(config), {"repairs": []})
    return [r for r in rec.get("repairs") or [] if r.get("state") == "applied"]


def changed_files(kit=KIT):
    """The kit's tracked files that differ from its checkout (the release), and untracked files a repair may add.
    -> sorted kit-relative paths, or None when the kit is no git checkout."""
    r = subprocess.run(["git", "-C", kit, "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                       text=True)
    if r.returncode != 0:
        return None
    return sorted(ln[3:].strip() for ln in r.stdout.splitlines() if ln.strip())


def differences(config, kit=KIT):
    """-> (repairs in place, [unrecorded rel]): a file that differs from the release with no repair on record that
    leaves it as it reads now."""
    live = repairs(config)
    covered = {}
    for r in live:
        for f in r.get("files") or []:
            covered[f["rel"]] = f.get("sha")
    changed = changed_files(kit) or []
    unrecorded = [rel for rel in changed if covered.get(rel) is None or covered[rel] != sha(os.path.join(kit, rel))]
    return live, unrecorded


def status_lines(config, kit=KIT):
    """K4: the installed release, every repair on it, and each file that differs from it with no repair on record."""
    live, unrecorded = differences(config, kit)
    out = []
    for r in live:
        out.append("repair %s on %s: %s (%s), %s, digest %s" % (
            r["proposal"], r.get("release"), ", ".join(f["rel"] for f in r.get("files") or []), r.get("fault"),
            stamp(r.get("at")), r.get("digest")))
    for rel in unrecorded:
        out.append("changed with no repair on record: %s" % rel)
    w = window(config)
    if w:
        out.append("repair window open for %s until %s (%s)" % (w.get("proposal"), stamp(w.get("expires_at")),
                                                                w.get("state")))
    return out


def health(config, now=None, kit=KIT):
    """Health names every repair and every unrecorded difference, kept while it stands (floor's cause `repair`)."""
    now = time.time() if now is None else now
    import floor
    live, unrecorded = differences(config, kit)
    for r in live:
        floor.find(config, "kit", "the installed kit %s carries repair %s: %s (%s), applied %s, digest %s; a release "
                   "replaces it unless it carries it" % (r.get("release"), r["proposal"], ", ".join(
                       f["rel"] for f in r.get("files") or []), r.get("fault"), stamp(r.get("at")), r.get("digest")),
                   now, cause={"kind": "repair", "proposal": r["proposal"]})
    for rel in unrecorded:
        floor.find(config, "kit", "the installed kit's %s differs from its release, with no repair on record: a hand "
                   "change nothing recorded; factory repair status names it, a release replaces it" % rel, now,
                   cause={"kind": "repair", "file": rel})


def cause_stands(config, c, kit=KIT):
    live, unrecorded = differences(config, kit)
    if c.get("proposal"):
        return any(r["proposal"] == c["proposal"] for r in live)
    return c.get("file") in unrecorded


# ---------------------------------------------------------------- the order

ORDER = ("The owner opened a repair window for proposal %s (digest %s) until %s: %s. Run `factory repair apply %s` "
         "(the kit's command applies the filed diff and nothing else, keeps the files it replaces and runs its tests); "
         "then check the fault on the real factory; then `factory repair report %s --seen \"<what you saw>\"`, which "
         "files your report and closes the window. Never edit a kit file by hand, never ask for the window to be "
         "widened, and restart nothing: the report says what the owner restarts. Then end.")


def order_text(w, p):
    return ORDER % (w["proposal"], w["digest"], stamp(w["expires_at"]), p["fault"], w["proposal"], w["proposal"])


def give_order(config, w, p, sessions=None, poke=None, up=None, down=None, lane=None):
    """The millwright's order, as an install's manifest is given (K2): its session's first prompt when it is not
    running; when it is, a letter in issues, poked; and when the poke does not go in (the kit cannot type into the
    session) and its turn is over, the session is started again with the order as its first prompt. -> lines."""
    import fleetagent
    stems = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if len(stems) != 1:
        return ["the factory has %d millwrights: give the order by hand: %s" % (len(stems), order_text(w, p))]
    stem = stems[0]
    prompt = order_text(w, p)
    sessions = fleetagent.agents_up() if sessions is None else sessions
    import agentup
    asked = agentup.asked(config, stem)            # v21.10: a factory down typed from here on ends the start
    up = up or (lambda: start(config, stem, prompt, asked))
    failed = False
    if config.session(stem) not in sessions:
        got = up()
        failed = got.startswith(("factory-up exit", "not started"))
        if got != ALREADY_UP and not failed:      # v21.8: up since that look: its order goes by letter, as to one running
            return ["the millwright %s is started with its order: %s" % (stem, got)]
    path = fleetagent.file_letter(config, stem, "repair %s" % w["proposal"], "Repair %s" % w["proposal"],
                                  "a reply: your repair report, through factory repair report", prompt, next_free=True)
    if failed:                                    # v21.8: whatever starts it next finds its order
        return ["the millwright %s did not start (%s): its order is %s" % (stem, got, path)]
    said = (poke or (lambda: fleetagent.poke(config, stem, None, path)))()
    out = ["the order is %s; %s" % (path, said)]
    if said.startswith("poked "):
        return out
    import typist
    if lane is None:
        lane = typist.read_lane(config, stem, time.time())
    if typist.turn_state(config, stem, time.time(), lane) != "over":
        out.append("its session's turn runs or cannot be read: the letter waits on its list; factory restart %s "
                   "starts it with its list" % stem)
        return out
    (down or (lambda: stop(config, stem)))()
    out.append("the kit cannot type into its session: it is started again with the order as its first prompt: %s"
               % up())
    return out


ALREADY_UP = "its session is up already"           # factory-up's exit 3: started by another, its order not given


def start(config, stem, prompt, asked=None):
    import halt
    import shlex
    why = halt.door(config)                       # V20, the halt (H2): no session started for a job while halted
    if why:
        return "not started: " + why
    env = dict(os.environ, CLAUDE_ARGS=shlex.quote(prompt), **(asked or {}))
    env.pop("FACTORY_START_MODEL", None)          # v21.11: left over from another start; the millwright has its own
    r = subprocess.run([os.path.join(BIN, "factory-up"), "up", "--job", stem], env=env)
    if r.returncode == 3:
        return ALREADY_UP
    return "started" if r.returncode == 0 else "factory-up exit %d: start it by hand" % r.returncode


def stop(config, stem):
    subprocess.run([os.path.join(BIN, "factory-up"), "close", stem])    # v21.10: not the owner's down


def scout(config, what, now=None):
    """K1: the owner asks the millwright why something is broken: a letter in issues, an order on its list."""
    import fleetagent
    if not what or not what.strip():
        raise Refused("say what is broken: factory repair scout \"<what>\"")
    stems = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if len(stems) != 1:
        raise Refused("the factory has %d millwrights (needs exactly one)" % len(stems))
    body = ("The owner asks why this is broken: %s\n\nScout it as your charter's Diagnose says: reproduce it on a "
            "throwaway copy, find the cause at path:line, and report. If you see a fix, file it as a proposal "
            "(`factory repair file`) and say its name in your report; the owner reads it with `factory repair show` "
            "and decides." % what.strip())
    path = fleetagent.file_letter(config, stems[0], "scout", "Scout: %s" % what.strip()[:60],
                                  "a reply: why it is broken, and a proposal if you see a fix", body, next_free=True)
    return path


# ---------------------------------------------------------------- the command

def owner_only(what):
    if "CLAUDECODE" in os.environ:
        raise Refused("`factory repair %s` is the owner's alone: no agent opens, widens, closes or undoes a repair "
                      "window" % what)
    reason = lib().owner_shell_refusal()
    if reason:
        raise Refused("`factory repair %s` is the owner's alone: %s" % (what, reason))


def caller_stem(config):
    try:
        stem, _ = lib().session_agent(config)
        return stem
    except Exception:
        return None


def opt(argv, name, many=False):
    vals, rest, i = [], [], 0
    while i < len(argv):
        if argv[i] == name and i + 1 < len(argv):
            vals.append(argv[i + 1])
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    return (vals if many else (vals[-1] if vals else None)), rest


def body(argv, ctx):
    config = lib().config()
    refuse = lib().refuse
    if not argv:
        refuse("usage: factory repair file|show|scout|open|apply|report|close|undo|status ...")
    cmd, rest = argv[0], argv[1:]
    agent = "CLAUDECODE" in os.environ
    try:
        for line in sweep(config):
            print(line)
        if cmd == "file":
            fault, rest = opt(rest, "--fault")
            diff, rest = opt(rest, "--diff")
            tests, rest = opt(rest, "--test", many=True)
            undo_text, rest = opt(rest, "--undo")
            letter, rest = opt(rest, "--letter")
            if rest or not diff:
                refuse("usage: factory repair file --fault \"<one line>\" --diff <file> --test <kit path>... "
                       "--undo \"<how>\" [--letter <issues letter>]")
            p = file_proposal(config, fault, diff, tests, undo_text, letter, by=caller_stem(config) if agent else "owner")
            print("filed proposal %s, digest %s: %s" % (p["id"], p["digest"], ", ".join(p["files"])))
            print("the owner reads it with: factory repair show %s; and opens its window with: factory repair open %s"
                  % (p["id"], p["id"]))
        elif cmd == "show" and len(rest) == 1:
            for line in show_lines(load(config, rest[0])):
                print(line)
        elif cmd == "scout" and rest:
            owner_only("scout")
            print("asked the millwright: %s" % scout(config, " ".join(rest)))
        elif cmd == "open" and rest:
            owner_only("open")
            minutes, rest = opt(rest, "--minutes")
            if len(rest) != 1:
                refuse("usage: factory repair open <proposal> [--minutes N]")
            try:
                minutes = float(minutes) if minutes is not None else None
            except ValueError:
                refuse("--minutes is a number")
            w = open_window(config, rest[0], minutes)
            p = load(config, rest[0])
            print("repair window open for %s (digest %s) until %s: %s" % (w["proposal"], w["digest"],
                                                                          stamp(w["expires_at"]), ", ".join(w["files"])))
            for line in give_order(config, w, p):
                print(line)
        elif cmd == "apply" and len(rest) == 1:
            for line in apply(config, rest[0], by=caller_stem(config) if agent else "owner"):
                print(line)
        elif cmd == "report" and rest:
            seen, rest = opt(rest, "--seen")
            if len(rest) != 1:
                refuse("usage: factory repair report <proposal> --seen \"<what the real factory showed after>\"")
            path, lines = report(config, rest[0], seen, caller_stem(config) if agent else lib().owner_sender(config))
            for line in lines:
                print(line)
        elif cmd == "close" and not rest:
            owner_only("close")
            for line in close(config):
                print(line)
        elif cmd == "undo" and len(rest) == 1:
            owner_only("undo")
            for line in undo(config, rest[0]):
                print(line)
        elif cmd == "status" and not rest:
            print("installed: %s" % release_of(config))
            for line in status_lines(config) or ["no repair, and no file differs from the release"]:
                print(line)
        else:
            refuse("usage: factory repair file|show <p>|scout \"<what>\"|open <p>|apply <p>|report <p> --seen ...|"
                   "close|undo <p>|status")
    except Refused as r:
        refuse(str(r))
