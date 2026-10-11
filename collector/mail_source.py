"""Read-only mail source (SPEC 3.4): the letters addressed to the owner, as files.

`<mail_dir>/*.md` (not recursive) are unhandled, `<mail_dir>/handled/*.md` are handled. Nothing else in the tree is
read: no other subdirectory, no README, no dotfile, no symlink. Nothing is ever written. Nothing about a letter (body,
subject, sender) is logged or put in an exception message: this module only ever reports counts."""
import datetime
import os
import re
import stat
import threading

import agent_ingest

NAME_RE = re.compile(r"[A-Za-z0-9._-]+\.md")
MAX_READ = 256 * 1024
TRUNCATED = "\n\n[truncated]"
HEADER_LINES = 15
MAX_HANDLED = 100
MAX_UNHANDLED = 200
BODY_LIMIT = 8192          # bytes of body_md in the snapshot and in `mail` events
BODY_NOTE = "\n\n[truncated: full text on demand]"
ID_RE = re.compile(r"[A-Za-z0-9._-]+")


def truncate_body(text):
    """-> (text, truncated). At most BODY_LIMIT UTF-8 bytes are kept, cut on a line boundary where there is one and
    never inside a multi-byte character; BODY_NOTE is appended to a cut text."""
    raw = text.encode("utf-8")
    if len(raw) <= BODY_LIMIT:
        return text, False
    head = raw[:BODY_LIMIT].decode("utf-8", errors="ignore")
    nl = head.rfind("\n")
    if nl > 0:
        head = head[:nl]
    return head + BODY_NOTE, True


def public(msg):
    """The copy of a message that goes into a snapshot or an event: body truncated, body_truncated set."""
    body, cut = truncate_body(msg["body_md"])
    return dict(msg, body_md=body, body_truncated=cut)
POLL_INTERVAL = 5.0

_FIELD = {"from": re.compile(r"^\*\*From:\*\*\s*(.*)$", re.I), "subject": re.compile(r"^\*\*Subject:\*\*\s*(.*)$", re.I),
          "date": re.compile(r"^\*\*Date:\*\*\s*(.*)$", re.I), "asking": re.compile(r"^\*\*Asking for:\*\*\s*(.*)$", re.I)}
_DATE = re.compile(r"(\d{4})-(\d\d)-(\d\d)")


def plain(text, cap):
    """Markdown emphasis, code ticks and link targets removed, whitespace collapsed, bounded to cap characters."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`]+", "", text)
    text = "".join(c for c in text if c.isprintable() or c in " \t")
    return re.sub(r"\s+", " ", text).strip()[:cap].strip()


def first_words(text, cap):
    if len(text) <= cap:
        return text
    cut = text[:cap]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut).strip()


def read_capped(path):
    """The file's text, at most MAX_READ bytes (then TRUNCATED is appended), or None when it cannot be read as a
    regular file. Never follows a symlink. Errors are swallowed: nothing about the file goes anywhere."""
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        raw = b""
        while len(raw) <= MAX_READ:
            chunk = os.read(fd, MAX_READ + 1 - len(raw))
            if not chunk:
                break
            raw += chunk
    except OSError:
        return None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
    cut = len(raw) > MAX_READ
    text = raw[:MAX_READ].decode("utf-8", errors="replace")
    return text + TRUNCATED if cut else text


def build_message(stem, text, mtime, handled, tz):
    """The Message object (SPEC 3.4) for one letter. Headers are looked for in the first HEADER_LINES lines only."""
    found = {}
    for line in text.split("\n")[:HEADER_LINES]:
        for key, rx in _FIELD.items():
            m = rx.match(line.strip())
            if m and key not in found:
                found[key] = m.group(1)
    sender = plain(found.get("from", ""), 64)
    subject = plain(found.get("subject", ""), 200) or "(no subject)"
    mt = datetime.datetime.fromtimestamp(mtime, tz).replace(microsecond=0)
    received = mt
    d = _DATE.search(found.get("date", ""))
    if d:
        try:
            day = datetime.date(int(d.group(1)), int(d.group(2)), int(d.group(3)))
            received = datetime.datetime.combine(day, mt.time(), tzinfo=tz)
        except ValueError:
            received = mt
    token = re.match(r"[A-Za-z_]+", sender)
    kind = agent_ingest.ROSTER.get(token.group(0).lower()) if token else None
    return {"id": stem, "from": sender, "from_name": sender, "from_kind": kind, "from_model": None,
            "subject": subject, "tag": first_words(plain(found.get("asking", ""), 200), 40),
            "received_at": received.isoformat(), "handled": handled,
            "handled_at": mt.isoformat() if handled else None, "body_md": text}


class MailSource:
    def __init__(self, mail_dir, tz, max_handled=MAX_HANDLED, max_unhandled=MAX_UNHANDLED):
        self.dir = mail_dir
        self.tz = tz
        self.max_handled = max_handled
        self.max_unhandled = max_unhandled
        self.capped = False
        self.lock = threading.Lock()
        self._cache = {}      # (handled, name) -> (size, mtime_ns, message)
        self._visible = {}    # id -> full message; the snapshot and events carry public() copies of these
        self._by_id = {}      # id -> full message, every letter known (visible or not)
        self.counts = {"unhandled": 0, "handled": 0}
        self.ok = False
        self._first = True

    def _entries(self, path, handled):
        out = {}
        try:
            with os.scandir(path) as it:
                for e in it:
                    n = e.name
                    if n.startswith(".") or not NAME_RE.fullmatch(n) or n.lower().startswith("readme"):
                        continue
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode):
                        out[(handled, n)] = (st.st_size, st.st_mtime_ns)
        except OSError:
            return None
        return out

    def refresh(self):
        """Rescan both directories; re-read only new or changed files. -> the messages that are new or changed in
        the visible set (empty on the first call: the initial load is not an event storm)."""
        cur = {}
        top = self._entries(self.dir, False)
        sub = None
        hp = os.path.join(self.dir, "handled")
        try:
            if stat.S_ISDIR(os.lstat(hp).st_mode):
                sub = self._entries(hp, True)
        except OSError:
            sub = None
        if top is None:
            with self.lock:
                self.ok = False
                self._cache, self._visible, self._by_id = {}, {}, {}
                self.capped = False
                self.counts = {"unhandled": 0, "handled": 0}
                self._first = False
            return []
        cur.update(top)
        cur.update(sub or {})
        with self.lock:
            old = self._cache
        new = {}
        for key, (size, mtime_ns) in cur.items():
            prev = old.get(key)
            if prev is not None and prev[0] == size and prev[1] == mtime_ns:
                new[key] = prev
                continue
            handled, name = key
            text = read_capped(os.path.join(hp if handled else self.dir, name))
            if text is None:
                continue
            new[key] = (size, mtime_ns, build_message(name[:-3], text, mtime_ns / 1e9, handled, self.tz))
        by_id = {}
        for (handled, _), (_, _, msg) in new.items():
            if msg["id"] not in by_id or handled:       # a letter present in both places counts as handled
                by_id[msg["id"]] = msg
        unhandled = [m for m in by_id.values() if not m["handled"]]
        handled_l = sorted((m for m in by_id.values() if m["handled"]), key=lambda m: (datetime.datetime.fromisoformat(m["handled_at"]), m["id"]), reverse=True)
        unhandled.sort(key=lambda m: (datetime.datetime.fromisoformat(m["received_at"]), m["id"]), reverse=True)
        keep = unhandled[:self.max_unhandled] + handled_l[:self.max_handled]
        visible = {m["id"]: m for m in keep}
        with self.lock:
            changed = [] if self._first else [public(m) for i, m in sorted(visible.items(), key=lambda kv: kv[1]["received_at"])
                                              if self._visible.get(i) != m]
            self._first = False
            self._cache, self._visible, self._by_id = new, visible, by_id
            self.counts = {"unhandled": len(unhandled), "handled": len(handled_l)}
            self.capped = len(keep) < len(by_id)
            self.ok = True
        return changed

    def messages(self):
        """The snapshot list, newest first (by received_at, then id). Bodies are truncated (see public())."""
        with self.lock:
            return [public(m) for m in sorted(self._visible.values(), reverse=True,
                    key=lambda m: (datetime.datetime.fromisoformat(m["received_at"]), m["id"]))]

    def has(self, msg_id):
        with self.lock:
            return msg_id in self._by_id

    def get(self, msg_id):
        """The FULL message (body up to the read cap) for an id in the cache, else None. The id is matched exactly
        against the cached table; no path is built from it and no file is opened."""
        if not isinstance(msg_id, str) or not ID_RE.fullmatch(msg_id):
            return None
        with self.lock:
            m = self._by_id.get(msg_id)
            return None if m is None else dict(m, body_truncated=False)

    def status(self):
        with self.lock:
            if not self.ok:
                return {"ok": False, "error": "no mail directory"}
            return dict({"ok": True}, capped=self.capped, **self.counts)
