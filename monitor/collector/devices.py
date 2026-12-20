"""devices.py -- the monitor's remembered devices and pairing codes (v16.4). Standard library only.

A login makes a device: a random 32-byte secret, given once as the cookie's value; only its SHA-256 is kept, with a
name, when it was made, when it was last seen and when it expires (None: never). The record is
<tools_dir>/monitor/devices.json, mode 0600, the owner's: the fences keep it from every agent. Written whole to a
temporary file and renamed. Read again whenever it changes on disk, so `factory monitor devices --revoke` reaches a
running collector on its next request. A device past its own expiry is dropped when the file is read. With no path
the devices live in memory only (a restart forgets them), as the tests' default.

v21.1 (K2): a record that cannot be read (unreadable, half written, not a record of devices) is never taken for an empty
one. The devices already read are kept, nothing is written over the file, and status() says why, for Health. A device
added meanwhile lives in memory and is written once the record reads again. Only a record that is not there at all is
no devices.

A pairing code is 8 characters of Crockford base32 (no I, L, O or U; read back with O as 0 and I or L as 1), valid
for 5 minutes, used once; 5 wrong code tries void every code outstanding. Over 20 wrong tries (tokens and codes) in a
minute, every login answers 429 for a minute.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

DAY = 86400
LIFETIMES = (30, 90, 365, "never")            # what "Add a device" and the login form offer
NEVER_MAX_AGE = 400 * DAY                       # the longest a browser keeps a cookie, refreshed on each visit
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH, CODE_SECONDS, CODE_TRIES = 8, 300, 5
WRONG_PER_MINUTE, LOCK_SECONDS = 20, 60
NAME_MAX = 40
SEEN_EVERY = 60                                 # last-seen is written at most once a minute per device


class Unreadable(Exception):
    """v21.1 (the first review): a revoke or a lifetime change asked while the record cannot be read. It would change
    memory only, and be undone when the record reads again (a revoked phone let back in), so it is refused."""


def lifetime(value):
    """A lifetime as the login form, the list or the setting gives it -> days (int) or "never"; ValueError otherwise."""
    if value == "never":
        return "never"
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 3650:
        return value
    raise ValueError("a device's lifetime is a whole number of days from 1 to 3650, or \"never\"")


def offered(value):
    """A lifetime the form offers (30, 90, 365 or never) -> it; ValueError otherwise."""
    value = lifetime(value)
    if value not in LIFETIMES:
        raise ValueError("a device lasts 30 days, 90 days, 1 year or never")
    return value


def browser_name(agent):
    """The browser's family from a User-Agent header, cut to 40 characters: "Safari on iPhone"."""
    agent = agent or ""
    family = next((name for key, name in (("Edg/", "Edge"), ("Firefox/", "Firefox"), ("CriOS", "Chrome"),
                                          ("Chrome/", "Chrome"), ("Safari", "Safari")) if key in agent), "A browser")
    where = next((name for key, name in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
                                         ("Mac OS X", "Mac"), ("Windows", "Windows"), ("Linux", "Linux")) if key in agent), "")
    return clean_name(family + (" on " + where if where else ""))


def clean_name(name):
    name = re.sub(r"[^\x20-\x7e]", "", str(name or "")).strip()
    return name[:NAME_MAX] or "a device"


def digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def normal_code(code):
    """A code as typed: case, spaces and hyphens ignored; O read as 0, I and L as 1 (Crockford)."""
    code = re.sub(r"[\s-]", "", str(code or "")).upper().replace("O", "0").replace("I", "1").replace("L", "1")
    return code


class Devices:
    def __init__(self, path=None, clock=time.time):
        self.path, self.clock = path, clock
        self.lock = threading.Lock()
        self.devices = []
        self.stamp = None                       # (mtime_ns, size) of the file as last read
        self.codes = {}                         # code -> expiry
        self.code_wrong = 0
        self.wrong = []                         # times of wrong tries in the last minute
        self.locked_until = 0
        self.problem = None                     # v21.1 (K2): why the record could not be read, or None
        self.pending = []                       # devices added while it could not be read, written once it can
        with self.lock:
            self._load(force=True)

    # ---------------------------------------------------------------- the file
    def _stat(self):
        try:
            st = os.stat(self.path)
            return (st.st_mtime_ns, st.st_size, st.st_ino, st.st_mode, st.st_ctime_ns)
        except OSError:
            return None

    def _load(self, force=False):
        if not self.path:
            return
        stamp = self._stat()
        if not force and stamp == self.stamp and not self.problem:     # a record that failed is tried again each time
            return
        self.stamp = stamp
        try:
            with open(self.path, encoding="utf-8") as h:
                doc = json.load(h)
            if not isinstance(doc, dict) or not isinstance(doc.get("devices", []), list):
                raise ValueError("not a record of devices")
            found = [d for d in doc.get("devices", []) if isinstance(d, dict) and isinstance(d.get("hash"), str)]
        except FileNotFoundError:
            found = []                          # no record yet: no devices
        except (OSError, ValueError) as problem:
            # v21.1 (K2): never taken for an empty record; what was read before stays, and nothing is written
            self.problem = "the devices record %s could not be read (%s): the devices already read are kept and " \
                           "nothing is written over it" % (self.path, type(problem).__name__)
            return
        self.problem = None
        now = self.clock()
        kept = [d for d in found if d.get("expires") is None or d["expires"] > now]
        ids = {d.get("id") for d in kept}
        added = [d for d in self.pending if d.get("id") not in ids]
        self.devices, self.pending = kept + added, []
        if added or len(kept) != len(found):
            self._save()

    def _save(self):
        if not self.path or self.problem:       # v21.1 (K2): never over a record that could not be read
            return
        folder = os.path.dirname(self.path)
        os.makedirs(folder, mode=0o700, exist_ok=True)
        tmp = "%s.%d.tmp" % (self.path, os.getpid())
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            json.dump({"devices": self.devices}, h, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)
        self.stamp = self._stat()

    # ---------------------------------------------------------------- devices
    def add(self, name, days):
        """-> (secret, device). days: a lifetime (lifetime())."""
        days = lifetime(days)
        secret = secrets.token_urlsafe(32)
        now = self.clock()
        device = {"id": secrets.token_hex(6), "name": clean_name(name), "hash": digest(secret), "made": now, "seen": now,
                  "expires": None if days == "never" else now + days * DAY}
        with self.lock:
            self._load()
            self.devices.append(device)
            if self.problem:
                self.pending.append(device)     # v21.1 (K2): written once the record reads again
            self._save()
        return secret, dict(device)

    def status(self):
        """v21.1 (K2): {"ok": the record read, "why": None or why it could not be read}, for Health."""
        with self.lock:
            self._load()
            return {"ok": self.problem is None, "why": self.problem}

    def check(self, secret):
        """-> the device whose secret this is, its last-seen time brought up to date; None for no device, or one past its
        expiry (dropped)."""
        if not isinstance(secret, str) or not secret:
            return None
        h = digest(secret)
        with self.lock:
            self._load()
            now = self.clock()
            for d in self.devices:
                if hmac.compare_digest(d["hash"], h):
                    if d.get("expires") is not None and d["expires"] <= now:
                        self.devices.remove(d)
                        self._save()
                        return None
                    if now - d.get("seen", 0) >= SEEN_EVERY:
                        d["seen"] = now
                        self._save()
                    return dict(d)
        return None

    def listing(self):
        with self.lock:
            self._load()
            return [{k: d.get(k) for k in ("id", "name", "made", "seen", "expires")} for d in self.devices]

    def revoke(self, which):
        """which: a device's id or name, or "all". -> the devices revoked. Raises Unreadable while the record cannot be
        read (v21.1)."""
        with self.lock:
            self._load()
            if self.problem:
                raise Unreadable(self.problem)
            gone = [d for d in self.devices if which == "all" or which in (d["id"], d["name"])]
            if gone:
                self.devices = [d for d in self.devices if d not in gone]
                self._save()
        return gone

    def set_lifetime(self, device_id, days):
        """A device's lifetime from now: days, or "never". -> False when there is no such device."""
        days = lifetime(days)
        with self.lock:
            self._load()
            if self.problem:
                raise Unreadable(self.problem)
            for d in self.devices:
                if d["id"] == device_id:
                    d["expires"] = None if days == "never" else self.clock() + days * DAY
                    self._save()
                    return True
        return False

    @staticmethod
    def max_age(device, now):
        """The cookie's Max-Age: the device's time left, or 400 days for one that never expires."""
        if device.get("expires") is None:
            return NEVER_MAX_AGE
        return max(0, int(device["expires"] - now))

    # ---------------------------------------------------------------- pairing codes and the limit
    def new_code(self, days=None):
        """-> (code, expiry). days: the lifetime the device it adds will have (None: the login's own, or the default)."""
        now = self.clock()
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        with self.lock:
            self.codes = {c: v for c, v in self.codes.items() if v[0] > now}
            self.codes[code] = (now + CODE_SECONDS, days)
            self.code_wrong = 0
        return code, now + CODE_SECONDS

    def take_code(self, code):
        """-> (True, the lifetime it was made with) once for a code that is outstanding and unexpired, else (False, None);
        a wrong try counts against every code outstanding."""
        code, now = normal_code(code), self.clock()
        with self.lock:
            self.codes = {c: v for c, v in self.codes.items() if v[0] > now}
            for c in list(self.codes):
                if hmac.compare_digest(c, code):
                    days = self.codes.pop(c)[1]
                    return True, days
            self.code_wrong += 1
            if self.code_wrong >= CODE_TRIES:
                self.codes, self.code_wrong = {}, 0
        return False, None

    def locked(self):
        return self.clock() < self.locked_until

    def wrong_try(self):
        """One wrong token or code; over WRONG_PER_MINUTE in a minute locks every login for LOCK_SECONDS."""
        now = self.clock()
        with self.lock:
            self.wrong = [t for t in self.wrong if now - t < 60] + [now]
            if len(self.wrong) >= WRONG_PER_MINUTE:          # the next try is over the limit
                self.locked_until, self.wrong = now + LOCK_SECONDS, []
