"""front_door.py -- v21.1 (K1): the owner's sign-in proxy, trusted safely. Standard library only.

The owner's other services sit behind one front door that signs him in with a hardware security key. The collector
cannot check a key's signature with the standard library, so it trusts the front door instead, and a header alone is
not enough: a factory's agents run on the same machine and can send the monitor any header. So the front door passes
two: a secret only it and the monitor know (monitor.front_door_secret_header; its value in
monitor.front_door_secret_file, mode 0600, the owner's, kept from every agent by the fences) and the user who signed in
(monitor.front_door_user_header). A request is signed in when it carries the secret, compared in constant time, and its
user header names a user on monitor.front_door_users. Both, on every request.

Off unless monitor.front_door_users is set. Off, failing closed, with no file, a link, a file that is not the owner's
or that anyone else can read, an empty or short secret: state() says why, for Health and `factory status`. The file is
read again whenever it changes on disk, so a new secret (`factory monitor front-door`) ends the old at the next
request. The secret and the header names are never written to a log, a record, an export or a page.

    check(headers) -> ("none", None)   neither header: the cookie decides, as before (and always, while it is off)
                      ("in", user)     the secret and a listed user
                      ("wrong", None)  a header of the front door's with no secret, a wrong one or an unlisted user:
                                       any unsigned request, counted as a wrong try by the caller
"""
import hmac
import os
import stat
import threading

MIN_SECRET = 32                  # characters; `factory monitor front-door` writes 64
MAX_READ = 4096
SECRET_NAME = "front-door.key"   # beside the devices record, unless monitor.front_door_secret_file says otherwise


class FrontDoor:
    def __init__(self, secret_file, users, user_header, secret_header, uid=None):
        self.path = secret_file
        self.users = frozenset(u for u in (users or ()) if isinstance(u, str) and u)
        self.user_header, self.secret_header = user_header, secret_header
        self.uid = os.getuid() if uid is None else uid
        self.lock = threading.Lock()
        self._stamp = object()
        self._secret, self._why = None, None

    # ---------------------------------------------------------------- the secret's file
    def _read(self):
        """-> (secret, None) or (None, why it is off). Never follows a link; the owner's file, mode 0600 or tighter."""
        if not self.path:
            return None, "off: no secret file is set (monitor.front_door_secret_file)"
        try:
            st = os.lstat(self.path)
        except FileNotFoundError:
            return None, "off: no secret file yet (make one with `factory monitor front-door`)"
        except OSError as e:
            return None, "off: the secret file cannot be read (%s)" % type(e).__name__
        if not stat.S_ISREG(st.st_mode):
            return None, "off: the secret file is not a plain file (a link is never followed)"
        if st.st_uid != self.uid:
            return None, "off: the secret file is not the owner's"
        if st.st_mode & 0o077:
            return None, "off: the secret file is readable by others (mode %o; it must be 600)" % stat.S_IMODE(st.st_mode)
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, "rb") as h:
                raw = h.read(MAX_READ)
        except OSError as e:
            return None, "off: the secret file cannot be read (%s)" % type(e).__name__
        try:
            secret = raw.decode("ascii").strip()
        except UnicodeDecodeError:
            return None, "off: the secret file holds something other than a secret"
        if not secret:
            return None, "off: the secret file is empty"
        if len(secret) < MIN_SECRET or any(c.isspace() for c in secret):
            return None, "off: the secret is too short or not one word (make one with `factory monitor front-door`)"
        return secret, None

    def _stat(self):
        try:
            st = os.lstat(self.path) if self.path else None
            return st and (st.st_ino, st.st_mtime_ns, st.st_size, st.st_mode, st.st_uid)
        except OSError:
            return None

    def state(self):
        """-> (secret or None, None when on or why it is off). Read again when the file changes on disk."""
        if not self.users:
            return None, "off: no users are listed (monitor.front_door_users)"
        with self.lock:
            stamp = self._stat()
            if stamp != self._stamp:
                self._secret, self._why = self._read()
                self._stamp = stamp
            return self._secret, self._why

    def status(self):
        """{"on": bool, "why": None or why it is off}: what Health and `factory status` show. Never the secret."""
        secret, why = self.state()
        return {"on": secret is not None, "why": why}

    # ---------------------------------------------------------------- a request
    def check(self, headers):
        """headers: an email.message.Message (BaseHTTPRequestHandler.headers). See the module's docstring."""
        secrets_ = headers.get_all(self.secret_header) or []
        users = headers.get_all(self.user_header) or []
        if not secrets_ and not users:
            return "none", None
        secret, _ = self.state()
        if secret is None:
            return "none", None             # off: its headers are nothing, and counted as nothing
        if len(secrets_) != 1 or len(users) != 1:
            return "wrong", None
        given = secrets_[0].strip().encode("utf-8", "replace")
        if not hmac.compare_digest(given, secret.encode("ascii")):
            return "wrong", None
        user = users[0].strip()
        if user not in self.users:
            return "wrong", None
        return "in", user
