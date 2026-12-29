"""runnumbers.py -- every run request's number, run<n> (v16.5, K1). Standard library only.

A request takes the next number the first time an owner-side reader sees it (`factory runs` and the console,
`factory run`, `factory deny`, the auto-denial); the number is never reused, whatever the request's verdict. The record
is <tools_dir>/fleet/run-numbers.jsonl, mode 0600, the owner's (no agent writes tools_dir), one line a request:
{"n", "id", "seen", "batch"}. Every writer holds fcntl.flock on the file while it reads and appends, so two readers
seeing one new request at once give it one number.

ensure() numbers every request not yet numbered in the queue, in running/, withdrawn/ and handled/, oldest first: a handled one
by its first verdict's time, any other by its file's. On a factory's first run that is the backfill of its history; after
that, the new requests. A request is its id (its file name without .md): one rewritten keeps its number; one refiled is
a new file under a new id, and gets a new number (`refiles: run<n>` names its predecessor).

The monitor reads the record (numbers_by_id) and never writes it.
"""
import datetime
import fcntl
import json
import os
import re
import sys

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import mailnames  # noqa: E402
import names as naming  # noqa: E402

WHEN_RE = re.compile(r"^\*\*When:\*\*\s*(\S+)", re.MULTILINE)
BATCH_RE = re.compile(r"^batch:[ \t]*(\S+)[ \t]*$", re.MULTILINE)


def path(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "fleet", "run-numbers.jsonl")


def label(n):
    """A request's number as its identity: run57; "" when it has none yet."""
    return naming.beside("runs", n) if n else ""


def known(config):
    """The board's names as they are now; none where there is no board to read (yet)."""
    import board
    return board.names_now(config.vault_dir)


def name(n, rid, known_):
    """v2.0.0 (K2): a request's full name: its number, after the phase and the task it is of (p3-t212-run57). "" with no number."""
    if not n:
        return ""
    about = mailnames.about(rid + ".md", known_) or {}
    return naming.beside("runs", n, about.get("task") or about.get("goal"))


def parse_number(text):
    """"57", "run57" or "p3-t212-run57" -> 57; anything else -> None."""
    text = str(text or "").strip()
    return int(text) if re.fullmatch(r"[1-9][0-9]*", text) else naming.number_in("runs", text)


def _records(handle):
    handle.seek(0)
    out = []
    for line in handle.read().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue                         # a broken line is skipped; its number, if any, stays taken by max()
        if isinstance(r, dict) and isinstance(r.get("n"), int) and isinstance(r.get("id"), str):
            out.append(r)
    return out


def read(config):
    """-> the records, as written; [] when there are none. Read-only (the monitor's way in)."""
    try:
        with open(path(config), encoding="utf-8") as h:
            return _records(h)
    except OSError:
        return []


def numbers_by_id(config):
    out = {}
    for r in read(config):
        out.setdefault(r["id"], r["n"])
    return out


def ids_by_number(config):
    out = {}
    for r in read(config):
        out.setdefault(r["n"], r["id"])
    return out


def _text(p, limit=65536):
    try:
        with open(p, "rb") as h:
            return h.read(limit).decode("utf-8", "replace")
    except OSError:
        return ""


def _mtime(p):
    try:
        return os.lstat(p).st_mtime
    except OSError:
        return 0.0


def _when(verdict_path):
    m = WHEN_RE.search(_text(verdict_path, 4096))
    if not m:
        return None
    try:
        return datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:
        return None


def seen_requests(config):
    """[(time, id, batch)] of every request in the queue, running/, withdrawn/ (v16.8) and handled/, oldest first."""
    import fleetruns
    found = []
    handled = os.path.join(fleetruns.queue(config), config.layout["handled"])
    for folder, kind in ((handled, "handled"), (fleetruns.withdrawn_dir(config), "withdrawn"),
                         (fleetruns.running_dir(config), "running"), (fleetruns.queue(config), "queue")):
        try:
            names = sorted(n for n in os.listdir(folder) if n.endswith(".md") and not n.endswith(".verdict.md"))
        except OSError:
            continue
        for name in names:
            p = os.path.join(folder, name)
            if not os.path.isfile(p) or os.path.islink(p):
                continue
            rid = name[:-3]
            when = _when(os.path.join(folder, rid + ".verdict.md")) if kind == "handled" else None
            said = BATCH_RE.search(_text(p))
            found.append((when if when is not None else _mtime(p), rid, said.group(1) if said else None))
    found.sort(key=lambda f: (f[0], f[1]))
    return found


def ensure(config):
    """Number every request not yet numbered (see the module's note). -> {id: number} for every numbered request."""
    p = path(config)
    os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a+", encoding="utf-8") as h:
        fcntl.flock(h.fileno(), fcntl.LOCK_EX)
        try:
            records = _records(h)
            have = {r["id"]: r["n"] for r in reversed(records)}
            top = max([r["n"] for r in records] + [0])
            h.seek(0)
            raw = h.read()
            top = max([top] + [int(m) for m in re.findall(r'"n":\s*([0-9]+)', raw)])   # a broken line's number stays taken
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            lines = []
            for _, rid, batch in seen_requests(config):
                if rid in have:
                    continue
                top += 1
                have[rid] = top
                lines.append(json.dumps({"n": top, "id": rid, "seen": stamp, "batch": batch}) + "\n")
            if lines:
                h.write("".join(lines))
                h.flush()
                os.fsync(h.fileno())
        finally:
            fcntl.flock(h.fileno(), fcntl.LOCK_UN)
    os.chmod(p, 0o600)
    return have
