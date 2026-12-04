"""Read-only mail source: the letters addressed to the owner, as files.

`<mail_dir>/*.md` (not recursive) are unhandled, `<mail_dir>/handled/*.md` are handled. Nothing else in the tree is
read: no other subdirectory, no README, no dotfile, no symlink. Nothing is ever written. Nothing about a letter (body,
subject, sender) is logged or put in an exception message: this module only ever reports counts."""
import datetime
import os
import re
import stat
import threading

import factory_site as site  # noqa: E402
import health_source  # noqa: E402  (v19.5: a letter's kind, by Health's classifier)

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
# v16.8 (K7): `**Date:** 2026-11-12 22:25 -05:00`, the time and its zone optional (a date alone is still a date)
_DATETIME = re.compile(r"(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d)(?:\s*(Z|[+-]\d\d:?\d\d))?)?")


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


_FM_KEYS = {"from": "from", "subject": "subject", "date": "date", "asking for": "asking", "asking_for": "asking"}


def front_matter(text):
    """v15.2 (K5): the from, subject, date and asking-for of a letter that opens with a YAML block (`---` ... `---`)
    in place of the protocol's header block, so the owner never sees a blank letter. -> {} when it has none."""
    lines = text.lstrip("\ufeff").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    found = {}
    for line in lines[1:HEADER_LINES]:
        if line.strip() == "---":
            return found
        k, sep, v = line.partition(":")
        key = _FM_KEYS.get(k.strip().lower())
        if sep and key and key not in found:
            found[key] = v.strip().strip("'\"")
    return {}


def build_message(stem, text, mtime, handled, tz):
    """The Message object for one letter. Headers are looked for in the first HEADER_LINES lines only."""
    found = {}
    for line in text.split("\n")[:HEADER_LINES]:
        for key, rx in _FIELD.items():
            m = rx.match(line.strip())
            if m and key not in found:
                found[key] = m.group(1)
    if not found:
        found = front_matter(text)       # v15.2 (K5): a letter written with YAML front matter still shows who and what
    sender = plain(found.get("from", ""), 64)
    subject = plain(found.get("subject", ""), 200) or "(no subject)"
    mt = datetime.datetime.fromtimestamp(mtime, tz).replace(microsecond=0)
    received = mt
    d = _DATETIME.search(found.get("date", ""))
    if d:
        try:
            day = datetime.date(int(d.group(1)), int(d.group(2)), int(d.group(3)))
            if d.group(4) is None:              # a date alone: the letter's day at the file's time, as before
                received = datetime.datetime.combine(day, mt.time(), tzinfo=tz)
            else:                               # v16.8 (K7): the letter's own time, in its zone or the factory's
                zone = tz
                if d.group(6):
                    z = d.group(6).replace(":", "")
                    zone = datetime.timezone.utc if z == "Z" else datetime.timezone(
                        (1 if z[0] == "+" else -1) * datetime.timedelta(hours=int(z[1:3]), minutes=int(z[3:5])))
                received = datetime.datetime.combine(day, datetime.time(int(d.group(4)), int(d.group(5))),
                                                     tzinfo=zone).astimezone(tz)
        except ValueError:
            received = mt
    token = re.match(r"[A-Za-z_]+", sender)
    kind = site.SITE.roster.get(token.group(0).lower()) if token else None
    return {"id": stem, "from": sender, "from_name": sender, "from_kind": kind, "from_model": None,
            "subject": subject, "tag": first_words(plain(found.get("asking", ""), 200), 40),
            "kind": health_source.ask_kind(found.get("asking")),     # v19.5 (K7): as Health counts it
            "received_at": received.isoformat(), "handled": handled,
            "handled_at": mt.isoformat() if handled else None, "body_md": text}


class MailSource:
    """Bodies are held ONLY for the visible set (newest max_unhandled unhandled + newest max_handled handled). Every
    other letter is known by metadata alone: (handled, name) -> (size, mtime_ns, id, rank, handled), where `rank` is the
    letter's sort time (a datetime, no text). Counts come from that metadata, so they stay exact."""

    def __init__(self, mail_dir, tz, max_handled=MAX_HANDLED, max_unhandled=MAX_UNHANDLED):
        self.dir = mail_dir
        self.tz = tz
        self.max_handled = max_handled
        self.max_unhandled = max_unhandled
        self.capped = False
        self.lock = threading.Lock()
        self._meta = {}       # (handled, name) -> (size, mtime_ns, id, rank, handled): every letter known, no text
        self._bodies = {}     # (handled, name) -> full message: the visible set ONLY (at most max_unhandled + max_handled)
        self._visible = {}    # id -> the same full message objects as _bodies; snapshot and events carry public() copies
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

    def _select(self, meta):
        """-> (visible keys, unhandled count, handled count, distinct ids). From metadata only. A letter present in
        both places counts as handled."""
        win = {}
        for key, m in meta.items():
            if m[2] not in win or key[0]:
                win[m[2]] = key
        un, ha = [], []
        for i, key in win.items():
            (ha if key[0] else un).append((meta[key][3], i, key))
        un.sort(reverse=True)
        ha.sort(reverse=True)
        vis = [k for _, _, k in un[:self.max_unhandled]] + [k for _, _, k in ha[:self.max_handled]]
        return vis, len(un), len(ha), len(win)

    def mark_handled(self, mid):
        """v15.2 (K4): move the owner's letter <mid>.md, and its package folder <mid>/ if it has one, into his
        handled/, as the MCP server's handled() does. -> "moved" | "unknown" | "already". Only a regular file at the
        mailbox's root, by a name the mail reader accepts; nothing is moved over what handled/ holds; never a link."""
        if not NAME_RE.fullmatch(mid + ".md") or mid.startswith("."):
            return "unknown"
        src = os.path.join(self.dir, mid + ".md")
        hd = os.path.join(self.dir, "handled")
        dst = os.path.join(hd, mid + ".md")
        try:
            st = os.lstat(src)
        except OSError:
            return "already" if os.path.lexists(dst) else "unknown"
        if not stat.S_ISREG(st.st_mode):
            return "unknown"
        moves = [(src, dst)]
        pkg = os.path.join(self.dir, mid)
        if os.path.isdir(pkg) and not os.path.islink(pkg):
            moves.append((pkg, os.path.join(hd, mid)))
        if any(os.path.lexists(d) for _, d in moves):
            return "already"
        if os.path.islink(hd):
            return "unknown"
        os.makedirs(hd, exist_ok=True)
        for s_, d in moves:
            os.rename(s_, d)              # same filesystem: atomic, no copy
        return "moved"

    def message(self, mid):
        """The visible message of that id, or None."""
        with self.lock:
            for key, msg in self._bodies.items():
                if msg["id"] == mid:
                    return msg
        return None

    def refresh(self):
        """Rescan both directories; read only new or changed files (and, when a letter re-enters the visible set, that
        one letter again). -> the messages that are new or changed in the visible set (empty on the first call: the
        initial load is not an event storm; a letter that merely re-enters the visible set is not an event)."""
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
                self._meta, self._bodies, self._visible = {}, {}, {}
                self.capped = False
                self.counts = {"unhandled": 0, "handled": 0}
                self._first = False
            return []
        cur = dict(top)
        cur.update(sub or {})
        with self.lock:
            old_meta, old_bodies = self._meta, self._bodies
        meta = {}
        fresh = {}            # key -> message read in THIS scan; pruned so it never grows past ~2x the visible cap
        prune_at = 2 * (self.max_unhandled + self.max_handled) + 1
        for key, (size, mtime_ns) in cur.items():
            prev = old_meta.get(key)
            if prev is not None and prev[0] == size and prev[1] == mtime_ns:
                meta[key] = prev
                continue
            handled, name = key
            text = read_capped(os.path.join(hp if handled else self.dir, name))
            if text is None:
                continue
            msg = build_message(name[:-3], text, mtime_ns / 1e9, handled, self.tz)
            rank = datetime.datetime.fromisoformat(msg["handled_at"] if handled else msg["received_at"])
            meta[key] = (size, mtime_ns, msg["id"], rank, handled)
            fresh[key] = msg
            if len(fresh) >= prune_at:      # a letter outside the top-N of a subset is outside the top-N of the whole
                keep = set(self._select(meta)[0])
                fresh = {k: v for k, v in fresh.items() if k in keep}
        reread = {}           # letters that re-entered the visible set: read again, not events
        while True:
            vis, n_un, n_ha, n_ids = self._select(meta)
            bad = None
            for key in vis:
                if key in fresh or key in reread:
                    continue
                prev = old_bodies.get(key)
                if prev is not None and old_meta.get(key) == meta[key]:
                    reread[key] = prev          # still held from the last scan (not a re-read; just carried)
                    continue
                handled, name = key
                text = read_capped(os.path.join(hp if handled else self.dir, name))
                if text is None:
                    bad = key
                    break
                reread[key] = build_message(name[:-3], text, meta[key][1] / 1e9, handled, self.tz)
            if bad is None:
                break
            del meta[bad]
        bodies = {k: fresh[k] if k in fresh else reread[k] for k in vis}
        visible = {m["id"]: m for m in bodies.values()}
        with self.lock:
            changed = []
            if not self._first:
                for i, m in sorted(visible.items(), key=lambda kv: kv[1]["received_at"]):
                    key = (m["handled"], m["id"] + ".md")
                    if key in fresh and self._visible.get(i) != m:
                        changed.append(public(m))
            self._first = False
            self._meta, self._bodies, self._visible = meta, bodies, visible
            self.counts = {"unhandled": n_un, "handled": n_ha}
            self.capped = len(vis) < n_ids
            self.ok = True
        return changed

    def held(self):
        """The number of letter bodies currently held in memory (always <= max_unhandled + max_handled)."""
        with self.lock:
            return len(self._bodies)

    def messages(self):
        """The snapshot list, newest first (by received_at, then id). Bodies are truncated (see public())."""
        with self.lock:
            return [public(m) for m in sorted(self._visible.values(), reverse=True,
                    key=lambda m: (datetime.datetime.fromisoformat(m["received_at"]), m["id"]))]

    def has(self, msg_id):
        """True for an id in the visible set only."""
        with self.lock:
            return msg_id in self._visible

    def get(self, msg_id):
        """The FULL message (body up to the read cap) for an id in the VISIBLE set, else None (404). The id is matched
        exactly against the held table; no path is built from it and no file is opened."""
        if not isinstance(msg_id, str) or not ID_RE.fullmatch(msg_id):
            return None
        with self.lock:
            m = self._visible.get(msg_id)
            return None if m is None else dict(m, body_truncated=False)

    def status(self):
        with self.lock:
            if not self.ok:
                return {"ok": False, "error": "no mail directory"}
            return dict({"ok": True}, capped=self.capped, **self.counts)
