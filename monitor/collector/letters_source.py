"""Letters awaiting a reply: which agent is owed a letter reply, by whom, since when.

Reads the HEADER LINES of letters only. In every mailbox folder directly under the correspondence root (except _frozen/
and everybody/) and its handled/ folder, each letter is opened without following a symlink and read in CHUNK-byte
reads until the first line that is neither blank nor a `**Label:** value` header, or until MAX_HEADER_LINES lines or
MAX_HEADER_BYTES bytes. At most one CHUNK of bytes past the header block is ever in memory, and it is dropped unparsed.
Of the header lines only From, Asking for, Decision needed, Status, In reply to and Supersedes are looked at; To,
Subject and every other label are skipped. What is kept per letter is the sender's name, a few flags and the base
names that In reply to / Supersedes point at; never a subject, an ask, a body or a value.

Nothing is written. Nothing about a letter (name, path, header) is logged or put in an exception message: this module
reports counts and fixed error texts only. The page gets, per agent: the mailbox it waits on, a count and a time, and
for the owner's mailbox the Mail id of the oldest letter (the Mail view already shows those letters)."""
import datetime
import json
import os
import re
import stat
import threading
import time

import factory_site as site  # noqa: E402

MAX_HEADER_LINES = 40          # at most the first 40 lines
MAX_HEADER_BYTES = 8192        # and never more than this many bytes, whatever the line lengths
CHUNK = 256                    # bytes per read: the most that is ever read past the header block
MAX_VALUE = 300                # characters of a header value looked at
MAX_LINE = 1024                # bytes: a longer line is not a header line (and ends the header block)
MAX_LETTERS = 20000            # letters known at once, every mailbox together; past this a letter is skipped
HANDLED = "handled"
MAILBOX_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")
HEADER_RE = re.compile(r"^\*\*([^*\r\n]{1,40}?):\*\*(.*)$")
FILE_SENDER_RE = re.compile(r"^\d{4}-\d\d-\d\d-([^-]+)-")
SENDER_CUT_RE = re.compile(r",|\s*\(")
USED = ("from", "asking for", "decision needed", "status", "in reply to", "supersedes", "task", "subject", "verdict")
# v17.3 (K5): the inspector's verdict line, `**Verdict:** <one of these>` (closes OPEN Q17)
VERDICTS = ("tests accepted", "tests rejected", "done accepted", "done not accepted")


def verdict_of(values):
    """v17.3 (K5): the verdict a letter's `Verdict:` line gives: one of VERDICTS (case and markup ignored, a trailing
    full stop allowed), "bad" for a line that is none of them (never a guess), None when the letter has no line."""
    if not values:
        return None
    v = " ".join(re.sub(r"[`*_]", "", str(values[0])).split()).strip().rstrip(".").strip().lower()
    return v if v in VERDICTS else "bad"
READ_KEYS = ("unread", "read", "unread_since", "read_since")
MAX_EDGE_LETTERS = 200         # v17.5 (K3): per mail-graph link, the letters whose times are sent (the counts are whole)
SITE_READS = object()          # LettersSource's default: the factory's record of first reads (site.SITE.reads)
MAX_READS = 4 * 1024 * 1024    # bytes of the record read; past this the newest are not seen (the scan never fails on it)


def first_reads(path):
    """v16.8 (K2): {(agent, letter name)} from the read hook's record, one JSON line a first read; set() when it is
    missing or unreadable. Only the two names are kept."""
    out = set()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return out
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return out
        raw = os.read(fd, MAX_READS)
    except OSError:
        return out
    finally:
        os.close(fd)
    for line in raw.decode("utf-8", "replace").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("agent"), str) and isinstance(r.get("letter"), str):
            out.add((r["agent"], r["letter"]))
    return out


# ------------------------------------------------------------------ reading
def read_headers(path, labels=USED, form=None):
    """-> {label: [values]} for the labels in labels (USED unless the board asks for its letters' subjects), from the
    header block at the top of the file, or None when it is not a regular file that can be read. Never follows a
    symlink. Errors are swallowed (nothing about the file goes anywhere). form: a dict given gets "form", the header's
    kind from the first line that is not blank (v15.2, K5): "block", "front matter" or "other"."""
    fd = None
    found = {}
    first = [None]

    def note(line):
        if first[0] is None and line.strip():
            first[0] = line.decode("utf-8", errors="replace").strip().lstrip("\ufeff")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        buf, total, lines = b"", 0, 0
        while lines < MAX_HEADER_LINES:
            if b"\n" not in buf:
                if total >= MAX_HEADER_BYTES or not _may_be_header(buf):
                    break                                # the next line is already known not to be a header
                chunk = os.read(fd, min(CHUNK, MAX_HEADER_BYTES - total))
                if not chunk:
                    if buf:
                        note(buf)
                        _take(buf, found, labels)
                    break
                total += len(chunk)
                buf += chunk
                continue
            line, buf = buf.split(b"\n", 1)
            lines += 1
            note(line)
            if not _take(line, found, labels):
                break
        if form is not None:
            form["form"] = _form_of(first[0] if first[0] is not None else buf.decode("utf-8", errors="replace").strip())
        return found
    except OSError:
        return None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def _form_of(first):
    """v15.2 (K5): a letter's header kind from its first line that is not blank: "block" (the protocol's `**From:**`
    header block), "front matter" (a YAML block, `---`), v17.11 (K4) "other block" (a `Label:` line in another markup:
    `From: x`, `*From:* x`, `**From**: x`) or "none" (no header: prose, a heading, nothing)."""
    if re.match(r"^\*\*[A-Za-z][A-Za-z ]*:\*\*", first or ""):
        return "block"
    if (first or "") == "---":
        return "front matter"
    return "other block" if re.match(r"^[*_]{0,2}[A-Za-z][A-Za-z -]{0,30}[*_]{0,2}\s*:", first or "") else "none"


def _may_be_header(partial):
    """An unfinished line (no newline yet) that can still turn out blank or a header: so far only spaces, or spaces
    then the start of "**", and not longer than MAX_LINE. Anything else ends the header block without reading on."""
    if len(partial) > MAX_LINE:
        return False
    s = partial.lstrip(b" \t\r")
    return s[:2] == b"**"[:len(s[:2])]


def _take(raw, found, labels=USED):
    """One line of the header block. -> False at the first line that is neither blank nor a header (the scan stops)."""
    if len(raw) > MAX_LINE:
        return False
    line = raw.decode("utf-8", errors="replace").strip()
    if not line:
        return True
    m = HEADER_RE.match(line)
    if not m:
        return False
    label = " ".join(m.group(1).split()).lower()
    if label in labels:
        found.setdefault(label, []).append(m.group(2).strip()[:MAX_VALUE])
    return True


# ------------------------------------------------------------------ the rules (§3-5)
def _bare(value):
    return value.replace("`", "").replace("*", "").strip()


def sender_of(headers, name):
    """-> (sender, for_owner). §3: From up to the first comma or " (", trimmed, lower-cased, aliases mapped; without a
    From, the file name's sender segment. sender is None when there is neither."""
    values = headers.get("from")
    if values:
        v = _bare(values[0])
        s = SENDER_CUT_RE.split(v, 1)[0].strip().lower()
        return site.SITE.aliases.get(s, s) or None, bool(site.SITE.for_owner_re().search(v))
    m = FILE_SENDER_RE.match(name)
    if not m:
        return None, False
    s = m.group(1).lower()
    return site.SITE.aliases.get(s, s), False


def ask_of(headers):
    """-> None when the letter asks for a reply, else the verdict that says why not (§4)."""
    status = headers.get("status") or []
    if any("no reply owed" in v.lower() for v in status):
        return "status_no_reply"
    asks = (headers.get("asking for") or []) + (headers.get("decision needed") or [])
    if asks:
        notice = _mailclosed().is_notice        # v17.3 (K2): the kit's one notice test; a notice is never owed
        for v in asks:
            if not notice(v):
                return None
        return "ask_nothing"
    return None if status else "no_ask"


def targets(values):
    """The letter references in In reply to / Supersedes values -> [(folder, base)]: folder is "" or the part before
    the base name ("R", "R/handled"), with a leading correspondence/ and backticks or quotes dropped. A README.md
    reference names its letter folder."""
    out = []
    for v in values:
        for tok in re.split(r"[,\s]+", v):
            tok = tok.strip("`'\"<>()[]").strip()
            if not tok:
                continue
            parts = [p for p in tok.split("/") if p]
            if parts and parts[0] == "correspondence":
                parts = parts[1:]
            if len(parts) >= 2 and parts[-1].lower() == "readme.md":
                parts = parts[:-1]
            if parts:
                out.append(("/".join(parts[:-1]), parts[-1]))
    return out


def names_letter(refs, mailbox, name):
    """True when one of refs names the letter `name` of `mailbox` (base name, with or without .md, with or without a
    mailbox/ or mailbox/handled/ prefix)."""
    stem = name[:-3] if name.endswith(".md") else name
    for folder, base in refs:
        if folder not in ("", mailbox, mailbox + "/" + HANDLED):
            continue
        if base in (name, stem) or (base.endswith(".md") and base[:-3] == stem):
            return True
    return False


def _mailclosed():
    import sys
    kit_bin = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bin")
    if kit_bin not in sys.path:
        sys.path.insert(0, kit_bin)
    import mailclosed
    return mailclosed


class Letter:
    __slots__ = ("mailbox", "handled", "name", "rel", "sender", "for_owner", "ask", "replies", "supersedes", "mtime",
                 "about")

    def __init__(self, mailbox, handled, name, headers, mtime):
        self.mailbox, self.handled, self.name, self.mtime = mailbox, handled, name, mtime
        self.rel = "/".join([mailbox] + ([HANDLED] if handled else []) + [name])
        self.sender, self.for_owner = sender_of(headers, name)
        self.ask = ask_of(headers)                  # None = asks for a reply; else why not
        self.replies = targets(headers.get("in reply to") or [])
        self.supersedes = targets(headers.get("supersedes") or [])
        # v17.1 (K4): the tasks and work orders it names (bin/mailclosed.py), judged against the board at each scan
        hd = {k: (headers.get(k) or [""])[0] for k in ("task", "subject")}
        self.about = _mailclosed().named(name, hd, site.SITE.wo_prefix)


def find_loops(edges, roster):
    """§8.6: an agent -> agent edge is a loop edge when its target can reach its source back through agent -> agent
    edges. -> sorted lists of loop members (joined by union-find), sorted."""
    nxt = {}
    for e in edges:
        if e["to"] in roster:
            nxt.setdefault(e["from"], set()).add(e["to"])

    def reaches(a, b):
        seen, todo = set(), [a]
        while todo:
            x = todo.pop()
            if x == b:
                return True
            if x not in seen:
                seen.add(x)
                todo.extend(nxt.get(x, ()))
        return False

    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, outs in nxt.items():
        for b in outs:
            if reaches(b, a):
                parent[root(a)] = root(b)
    groups = {}
    for x in parent:
        groups.setdefault(root(x), []).append(x)
    return sorted(sorted(g) for g in groups.values() if len(g) > 1)


# ------------------------------------------------------------------ the source
class LettersSource:
    """Scans the correspondence tree; each scan re-reads only letters that are new or whose size or time changed.

    mailboxes: the watched mailboxes (--awaiting-mailboxes), or None for every folder under the root except _frozen
    and everybody. Unwatched folders are still read for the reply rule (§5.2), never judged as owed."""

    def __init__(self, root, tz, mailboxes=None, roster=None, clock=time.time, reads=SITE_READS, vault=None):
        self.root, self.tz, self.clock = root, tz, clock
        # v17.1 (K4): the board, for "about a closed task" (bin/mailclosed.py); None: nothing is closed
        self._board = _mailclosed().Cached(vault, clock=clock) if vault else None
        self._reads = reads    # v16.8 (K2): <tools_dir>/watch/reads.jsonl; SITE_READS: the factory's (site.SITE.reads)
        self.only = None if mailboxes is None else list(mailboxes)
        self._roster = roster
        self.lock = threading.Lock()
        self._cache = {}       # (mailbox, handled, name) -> (size, mtime_ns, Letter | None)
        self._first = {}       # rel -> epoch of the letter's time when first seen (§6: an edit does not reset it)
        self.last = None       # the last scan's result
        self._status = {"ok": False, "error": "not scanned yet"}

    @property
    def roster(self):
        """The roster given at construction, else the factory's (site.SITE.roster), read when used."""
        return site.SITE.roster if self._roster is None else self._roster

    def _iso(self, t):
        return datetime.datetime.fromtimestamp(t, self.tz).replace(microsecond=0).isoformat()

    def _mailboxes(self):
        out = []
        with os.scandir(self.root) as it:
            for e in it:
                if e.name in site.SITE.excluded or e.name.startswith(".") or not MAILBOX_RE.fullmatch(e.name):
                    continue
                if e.is_dir(follow_symlinks=False):
                    out.append(e.name)
        return sorted(out)

    def _entries(self, path):
        """-> [(name, stat path, is_dir_letter)] for one folder, or None when it cannot be listed. Symlinks and dot
        files are left out; a letter folder is one that holds a README.md."""
        out = []
        try:
            with os.scandir(path) as it:
                for e in it:
                    n = e.name
                    if n.startswith(".") or e.is_symlink():
                        continue
                    if e.is_file(follow_symlinks=False):
                        if n.endswith(".md") and not n.lower().startswith("readme"):
                            out.append((n, e.path, False))
                    elif e.is_dir(follow_symlinks=False) and n != HANDLED:
                        out.append((n, os.path.join(e.path, "README.md"), True))
        except OSError:
            return None
        return out

    def _letters(self, mailbox, handled, seen, counts):
        path = os.path.join(self.root, mailbox, *([HANDLED] if handled else []))
        if handled:
            try:
                if not stat.S_ISDIR(os.lstat(path).st_mode):
                    return []
            except OSError:
                return []
        entries = self._entries(path)
        if entries is None:
            if not handled:
                counts["skipped"] += 1
            return []
        out = []
        for name, file_path, is_dir in entries:
            key = (mailbox, handled, name)
            try:
                st = os.lstat(file_path)
            except OSError:
                if not is_dir:
                    counts["skipped"] += 1
                continue                                 # a folder without a README.md is not a letter
            if not stat.S_ISREG(st.st_mode) or len(seen) >= MAX_LETTERS:
                counts["skipped"] += 1
                continue
            prev = self._cache.get(key)
            if prev is not None and prev[0] == st.st_size and prev[1] == st.st_mtime_ns:
                letter = prev[2]
            else:
                headers = read_headers(file_path)
                letter = None if headers is None else Letter(mailbox, handled, name, headers, st.st_mtime)
            seen[key] = (st.st_size, st.st_mtime_ns, letter)
            if letter is None:
                counts["skipped"] += 1
                continue
            out.append(letter)
        return out

    def scan(self):
        """Rescan. -> the result (also kept as .last): mailboxes (watched), awaiting {agent: [{to, count, since,
        oldest_file}]}, fleet (the same as Agent.awaiting lists, §7: oldest_id is the Mail id, the file name without
        .md, of the oldest owed letter to the owner, else null), asks {"<owner>/<name>": bool} for the unhandled letters in
        the owner's mailbox, verdicts {rel: why} for every letter in a watched mailbox, edges, loops, letters, skipped."""
        try:
            boxes = self._mailboxes()
        except OSError:
            with self.lock:
                self._cache, self._first = {}, {}
                self._status = {"ok": False, "error": "no correspondence directory"}
                self.last = empty(self.only or [])
            return self.last
        watched = [b for b in boxes if self.only is None or b in self.only]
        seen, counts = {}, {"skipped": 0}
        letters = []
        for box in boxes:
            for handled in (False, True):
                letters.extend(self._letters(box, handled, seen, counts))
        first = {}
        for L in letters:
            first[L.rel] = self._first.get(L.rel, L.mtime)
        res = self._judge(letters, watched, first)
        res["letters"] = sum(1 for L in letters if L.mailbox in watched)
        res["skipped"] = counts["skipped"]
        with self.lock:
            self._cache, self._first = seen, first
            self._status = {"ok": True, "mailboxes": len(watched), "letters": res["letters"], "skipped": res["skipped"]}
            self.last = res
        return res

    def _judge(self, letters, watched, first):
        owner = site.SITE.owner
        by_box = {}
        for L in letters:
            by_box.setdefault(L.mailbox, []).append(L)
        verdicts, owed = {}, []
        brd = self._board.get() if self._board is not None else None
        for L in letters:
            if L.mailbox not in watched:
                continue
            verdicts[L.rel] = v = self._verdict(L, by_box, first, brd)
            if v == "owed":
                owed.append(L)
        groups = {}
        for L in owed:
            groups.setdefault((L.sender, L.mailbox), []).append(L)
        awaiting, edges = {}, []
        path = getattr(site.SITE, "reads", None) if self._reads is SITE_READS else self._reads
        reads = first_reads(path) if path else None
        reader = {m: s for s, _, m in getattr(site.SITE, "outside", ())}      # a mailbox's agent: issues, the millwright's
        for (agent, to), ls in groups.items():
            ls.sort(key=lambda L: (first[L.rel], L.name))
            since = first[ls[0].rel]
            mail = next((L.name[:-3] for L in ls if L.name.endswith(".md")), None) if to == owner else None
            row = {"to": to, "count": len(ls), "since": since, "oldest_file": ls[0].rel if to == owner else None,
                   "oldest_id": mail}
            if reads is not None:          # v16.8 (K2): unread apart from read and not answered, each with its oldest
                done = [L for L in ls if (reader.get(to, to), L.name) in reads]
                todo = [L for L in ls if (reader.get(to, to), L.name) not in reads]
                row.update(unread=len(todo), read=len(done), unread_since=first[todo[0].rel] if todo else None,
                           read_since=first[done[0].rel] if done else None)
            awaiting.setdefault(agent, []).append(row)
            edges.append(dict({"from": agent, "to": to, "count": len(ls), "since": since},
                              **{k: row[k] for k in READ_KEYS if k in row}))
        for rows in awaiting.values():
            rows.sort(key=lambda r: (r["to"] != owner, r["since"], r["to"]))
        edges.sort(key=lambda e: (e["to"] != owner, e["since"], e["from"], e["to"]))
        for rows in awaiting.values():
            for r in rows:
                for k in ("since", "unread_since", "read_since"):
                    if r.get(k) is not None:
                        r[k] = self._iso(r[k])
        asks = {L.rel: verdicts[L.rel] == "owed" for L in letters if L.mailbox == owner and not L.handled
                and L.mailbox in watched}
        mail_edges = self._mail_edges(letters, watched, verdicts, first, reads, reader, brd)
        return {"mailboxes": watched, "asks": asks, "verdicts": verdicts, "loops": find_loops(edges, self.roster),
                "mail_edges": mail_edges,
                "awaiting": {a: [{k: r[k] for k in ("to", "count", "since", "oldest_file") + READ_KEYS if k in r}
                                 for r in rows] for a, rows in awaiting.items()},
                "edges": [dict(e, **{k: self._iso(e[k]) for k in ("since", "unread_since", "read_since")
                                     if e.get(k) is not None}) for e in edges],
                "fleet": {a: [{k: r[k] for k in ("to", "count", "since", "oldest_id") + READ_KEYS if k in r}
                              for r in rows] for a, rows in awaiting.items()}}

    def _mail_edges(self, letters, watched, verdicts, first, reads, reader, brd):
        """v17.5 (K3): the mail graph's links. Per (from, to), the letters open between them: at the top of a watched
        mailbox, not answered or superseded, not about a closed task (v17.1's function, as in _verdict), a notice
        included. `to` is the mailbox's agent; the kit's own letters and an agent's to itself are no link. Counts and
        times only: per letter its time and two flags, never a name."""
        owner = site.SITE.owner
        groups = {}
        for L in letters:
            if L.handled or L.mailbox not in watched or L.sender is None:
                continue
            if verdicts.get(L.rel) in ("answered", "superseded", "closed_task", "handled"):
                continue
            to = reader.get(L.mailbox, L.mailbox)
            frm = owner if (L.for_owner or L.sender == owner) else L.sender
            if frm == to or frm == site.KIT_SENDER:
                continue
            if (L.mailbox != owner and brd is not None
                    and _mailclosed().closed_named(L.about[0], L.about[1], brd, site.SITE.wo_prefix)):
                continue
            groups.setdefault((frm, to), []).append(L)
        out = []
        for (frm, to), ls in groups.items():
            ls.sort(key=lambda L: (first[L.rel], L.name))
            unread = (lambda L: (to, L.name) not in reads) if reads is not None else (lambda L: None)
            rows = [{"t": self._iso(first[L.rel]), "unread": unread(L), "owed": verdicts.get(L.rel) == "owed"}
                    for L in ls[:MAX_EDGE_LETTERS]]
            todo = [L for L in ls if unread(L)] if reads is not None else []
            out.append({"from": frm, "to": to, "count": len(ls),
                        "unread": len(todo) if reads is not None else None,
                        "read": len(ls) - len(todo) if reads is not None else None,
                        "owed": sum(1 for L in ls if verdicts.get(L.rel) == "owed"),
                        "oldest": self._iso(first[ls[0].rel]),
                        "oldest_unread": self._iso(first[todo[0].rel]) if todo else None, "letters": rows})
        out.sort(key=lambda e: (e["oldest"], e["from"], e["to"]))
        return out

    def _verdict(self, L, by_box, first, brd=None):
        owner = site.SITE.owner
        if L.handled:
            return "handled"
        if L.sender not in self.roster:
            return "not_agent"
        if L.ask is not None:
            return L.ask
        R, S = L.mailbox, L.sender
        for X in by_box.get(S, ()):                         # §5.2: a reply from R in S/ or S/handled/
            by_r = X.sender == R or (R == owner and (X.for_owner or X.sender == owner))
            if by_r and names_letter(X.replies, R, L.name):
                return "answered"
        for X in by_box.get(R, ()):                         # §5.3: a later letter from S in R supersedes it
            if X is not L and X.sender == S and first[X.rel] >= first[L.rel] and names_letter(X.supersedes, R, L.name):
                return "superseded"
        # v17.1 (K4): its task is done, nothing is owed on it; never in the owner's mailbox (the review of #22, item 5),
        # which the sweep never touches either
        if R != owner and brd is not None and _mailclosed().closed_named(L.about[0], L.about[1], brd, site.SITE.wo_prefix):
            return "closed_task"
        return "owed"

    # -------------------------------------------------------------- what the collector sends
    def status(self):
        """sources.letters: counts, or a fixed error text. Never a path."""
        with self.lock:
            return dict(self._status)


def empty(watched):
    return {"mailboxes": sorted(watched), "awaiting": {}, "asks": {}, "verdicts": {}, "edges": [], "loops": [], "mail_edges": [],
            "fleet": {}, "letters": 0, "skipped": 0}


def owed_mail_ids(res):
    """The Mail ids (file names without .md) of the letters in the owner's mailbox that are owed a reply: Message.asks (§7)."""
    return {rel.split("/", 1)[1][:-3] for rel, owed in res["asks"].items() if owed and rel.endswith(".md")}
