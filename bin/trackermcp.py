"""trackermcp.py -- v2.0.0 (part 5, K1): the adapter between the kit and a tracker that is an MCP server over HTTP.
Standard library only; the settings and the record are bin/tracker.py's.

One POST a message to one address, as the Model Context Protocol's streamable HTTP has it: protocol 2026-07-28 (no
session, asked for with server/discover), or, from a server that does not know it, 2025-11-25 (initialize, then its
session's id on every message). An answer comes as JSON or as an event stream; both are read, under one deadline for
the whole exchange and a cap on its size. No redirect is followed: the key goes to the address set and nowhere else.

What went wrong is one of three, and the caller lives by the difference:
  Down     the call did not reach the tool: it can be made again
  Lost     it was sent and no answer came: whether the tool did it is not known
  Refused  the tracker answered no, or something that cannot be read
"""
import base64
import http.client
import json
import re
import socket
import ssl
import threading
import time
from urllib.parse import quote, urlsplit

MODERN, LEGACY = "2026-07-28", "2025-11-25"
META = "io.modelcontextprotocol/"
CLIENT = {"name": "code-factory", "version": "2"}
CAP = 4 * 1024 * 1024                    # bytes of one answer
UNSENT = (401, 403, 404, 405, 406, 408, 413, 415, 429, 503)      # the server says it did not take the call
BUSY = (408, 429, 503)                   # ... for now, whatever its answer's body says
MISMATCH = -32020                        # 2026-07-28: a parameter wanted in a header too
INTERNAL = -32603
UNRUN = (-32700, -32600, -32601, -32602) + tuple(range(-32029, -32019))      # said before a tool runs; any other may be after
KEY_SHOWN = "(the key)"


class Trouble(Exception):
    """One line for a person, with nothing of the key in it. code: the JSON-RPC error's; status: the HTTP answer's; both
    None when no answer came. ran: a tool's own error, said by the tool itself, which may have done its work first."""

    def __init__(self, text, code=None, status=None, ran=False):
        super().__init__(text)
        self.code, self.status, self.ran = code, status, ran


class Down(Trouble):
    pass


class Lost(Trouble):
    pass


class Refused(Trouble):
    pass


def _read(text):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def _hang_up(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _header(value):
    """A header's value: as it is when it is plain ASCII, else the protocol's base64 form."""
    text = value if isinstance(value, str) else json.dumps(value)
    if text and text.isascii() and text.isprintable() and text.strip() == text and not text.startswith("=?base64?"):
        return text
    return "=?base64?%s?=" % base64.b64encode(text.encode("utf-8")).decode("ascii")


def _mirrored(schema, args):
    """{header: value} of the arguments a tool's schema wants in a header too (x-mcp-header), nested ones included."""
    out = {}
    for name, prop in ((schema or {}).get("properties") or {}).items():
        if not isinstance(prop, dict) or not isinstance(args, dict) or args.get(name) is None:
            continue
        wanted = prop.get("x-mcp-header")
        if isinstance(wanted, str) and re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", wanted):
            out["Mcp-Param-" + wanted] = _header(args[name])
        elif isinstance(args[name], dict):
            out.update(_mirrored(prop, args[name]))
    return out


class Client:
    """One exchange with the tracker: opened, asked, closed. `header` is (name, value) carrying the key, or None."""

    def __init__(self, url, header=None, secret=None, timeout=90, clock=time.monotonic):
        parts = urlsplit(url)
        self.secure = parts.scheme == "https"
        self.host, self.port = parts.hostname, parts.port or (443 if self.secure else 80)
        self.target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        self.header, self.secret = header, secret
        self.clock, self.timeout, self.until = clock, timeout, clock() + timeout
        self.version = self.session = None
        self.n = 0
        self.said = None
        self.schemas = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    def clean(self, text):
        """Text of the tracker's for a person: one line, short, the key out of it."""
        text = str(text)
        for secret in {self.secret, quote(self.secret, safe="")} if self.secret else ():
            text = text.replace(secret, KEY_SHOWN)
        text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
        return text[:200] + ("..." if len(text) > 200 else "")

    def left(self):
        left = self.until - self.clock()
        if left <= 0:
            raise TimeoutError
        return left

    def _reach(self, address, *_):
        """A connection to the first of the host's addresses that takes one: a dead one never has all the time there is."""
        found = socket.getaddrinfo(*address, 0, socket.SOCK_STREAM)
        for n, (family, kind, proto, _, where) in enumerate(found, 1):
            sock = None
            try:
                sock = socket.socket(family, kind, proto)
                sock.settimeout(self.left() if n == len(found) else min(10, self.left() / (len(found) - n + 1)))
                sock.connect(where)
                sock.settimeout(self.left())      # what comes next on it, TLS first, has the rest of the time
                return sock
            except OSError:
                if sock is not None:
                    sock.close()
                if n == len(found):
                    raise
        raise OSError("it has no address")

    # ------------------------------------------------------------ one message

    def _post(self, message, extra=()):
        """-> (status, headers, the answer to this message or None). Down before it is sent, Lost after."""
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "User-Agent": "code-factory", "Connection": "close"}
        if self.version:
            headers["MCP-Protocol-Version"] = self.version
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        headers.update(extra)
        if self.header:
            headers[self.header[0]] = self.header[1]
        body = json.dumps(message).encode("utf-8")
        conn = None
        try:
            try:
                kind = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
                more = {"context": ssl.create_default_context()} if self.secure else {}
                conn = kind(self.host, self.port, timeout=self.left(), **more)
                conn._create_connection = self._reach
                conn.connect()
                left = self.left()
            except (OSError, http.client.HTTPException, UnicodeError) as problem:
                raise Down("the tracker cannot be reached (%s)" % type(problem).__name__) from None
            sock = conn.sock                      # each read is bounded by itself; this bounds them all
            late = threading.Timer(left, _hang_up, (sock,))
            late.daemon = True
            late.start()
            try:
                sock.settimeout(left)
                conn.request("POST", self.target, body, headers)
                got = conn.getresponse()
                return got.status, got.headers, self._answer(conn, got, message.get("id"))
            except TimeoutError:
                raise Lost("the tracker did not answer in time") from None
            except (OSError, http.client.HTTPException) as problem:
                if self.clock() >= self.until:
                    raise Lost("the tracker did not answer in time") from None
                raise Lost("the tracker's answer was cut off (%s)" % type(problem).__name__) from None
            finally:
                late.cancel()
        finally:
            if conn is not None:
                conn.close()

    def _chunks(self, conn, got):
        size, whole = 0, got.length               # noted first: an older Python's read1 does not count it down
        while whole is None or size < whole:
            if conn.sock is not None:
                conn.sock.settimeout(self.left())
            self.left()
            chunk = got.read1(65536)
            if not chunk:
                if whole:                         # fewer bytes than it said
                    raise http.client.IncompleteRead(b"")
                self.left()                       # ended by the hang-up at the deadline, and not by the tracker
                return
            size += len(chunk)
            if size > CAP:
                raise Lost("the tracker's answer is larger than %d bytes" % CAP, status=got.status)
            yield chunk

    def _answer(self, conn, got, want):
        """The JSON-RPC message with this id, from a JSON body or an event stream; None when there is none."""
        if "text/event-stream" not in (got.headers.get("Content-Type") or "").lower():
            return self._mine(b"".join(self._chunks(conn, got)), want)
        if want is None:
            return None
        kept = b""
        for chunk in self._chunks(conn, got):
            kept = (kept + chunk).replace(b"\r\n", b"\n")
            while b"\n\n" in kept:
                event, kept = kept.split(b"\n\n", 1)
                found = self._event(event, want)
                if found is not None:
                    return found
        found = self._event(kept, want)
        if found is None:
            raise Lost("the tracker closed its answer before it was whole", status=got.status)
        return found

    def _event(self, event, want):
        data = [line[5:].removeprefix(b" ") for line in event.split(b"\n") if line.startswith(b"data:")]
        return self._mine(b"\n".join(data), want) if data else None

    @staticmethod
    def _mine(raw, want):
        try:
            got = json.loads(raw)
        except (ValueError, RecursionError):
            return None
        for m in got if isinstance(got, list) else [got]:
            if isinstance(m, dict) and ("result" in m or "error" in m) and (m.get("id") == want or (
                    m.get("id") is None and "error" in m)):
                return m
        return None

    def ask(self, method, params=None, extra=()):
        """One request -> its result, a table."""
        self.n += 1
        params = dict(params or {})
        headers = {}
        if self.version == MODERN:
            params["_meta"] = {META + "protocolVersion": MODERN, META + "clientInfo": CLIENT,
                               META + "clientCapabilities": {}}
            headers["Mcp-Method"] = method
            if "name" in params:
                headers["Mcp-Name"] = _header(params["name"])
        headers.update(extra)
        status, _, answer = self._post({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}, headers)
        return self._result(status, answer)

    def _result(self, status, answer):
        error = (answer or {}).get("error")
        if status in (401, 403):
            raise Down("the tracker refused the key (HTTP %d)" % status, status=status)
        if status in BUSY:
            raise Down("the tracker is busy (HTTP %d)" % status, status=status)
        if isinstance(error, dict):
            said, code = self.clean(error.get("message") or "no reason given"), error.get("code", 0)
            if code == INTERNAL or status >= 500:
                raise Lost("the tracker failed while it worked: %s" % said, code, status)
            raise Refused("the tracker refused it: %s" % said, code, status)
        if status in UNSENT:
            raise Down("the tracker did not take it (HTTP %d)" % status, status=status)
        if status >= 500:
            raise Lost("the tracker failed (HTTP %d)" % status, status=status)
        if not 200 <= status < 300:
            raise Down("the tracker answered HTTP %d%s" % (
                status, ": a redirect is not followed" if 300 <= status < 400 else ""), status=status)
        result = (answer or {}).get("result")
        if not isinstance(result, dict):
            raise Lost("the tracker's answer cannot be read", status=status)
        return result

    # ------------------------------------------------------------ the exchange

    def open(self):
        """Settle which protocol the server speaks. Nothing is asked of a tool yet, so a lost answer is Down."""
        try:
            self.version = MODERN
            try:
                if MODERN in (self.ask("server/discover").get("supportedVersions") or ()):
                    return
            except Trouble as problem:            # an older server answers that it knows no such method, in its own way
                if problem.code is None and (problem.status is None or problem.status in (401, 403, 502, 504) + BUSY
                                             or 300 <= problem.status < 400):
                    raise
            self.version = None
            self._initialize()
        except Lost as problem:
            raise Down(str(problem)) from None

    def _initialize(self):
        self.n += 1
        status, headers, answer = self._post({"jsonrpc": "2.0", "id": self.n, "method": "initialize", "params": {
            "protocolVersion": LEGACY, "capabilities": {}, "clientInfo": CLIENT}})
        result = self._result(status, answer)
        version = result.get("protocolVersion")
        self.version = version if isinstance(version, str) and re.fullmatch(r"[\d-]{10}", version) else LEGACY
        session = headers.get("Mcp-Session-Id")
        self.session = session if session and session.isascii() and session.isprintable() else None
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def close(self):
        """An older server is told its session is over; whether it hears is its own affair."""
        if not self.session:
            return
        headers = {"Mcp-Session-Id": self.session, "MCP-Protocol-Version": self.version or LEGACY}
        if self.header:
            headers[self.header[0]] = self.header[1]
        self.session = None
        try:
            kind = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
            conn = kind(self.host, self.port, timeout=3)
            late = None
            try:
                conn.connect()
                late = threading.Timer(3, _hang_up, (conn.sock,))
                late.daemon = True
                late.start()
                conn.request("DELETE", self.target, headers=headers)
                conn.getresponse()
            finally:
                if late:
                    late.cancel()
                conn.close()
        except (OSError, http.client.HTTPException):
            pass

    def tools(self):
        """{name: its input schema}, every page."""
        out, cursor = {}, None
        for _ in range(100):
            got = self.ask("tools/list", {"cursor": cursor} if cursor else {})
            for t in got.get("tools") or ():
                if isinstance(t, dict) and isinstance(t.get("name"), str):
                    out[t["name"]] = t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else {}
            cursor = got.get("nextCursor")
            if not cursor:
                break
        self.schemas = out
        return out

    def _run(self, name, args, *headers):
        try:
            return self.ask("tools/call", {"name": name, "arguments": args}, *headers)
        except Down as problem:                   # the server works and will not take this call: this tool's no
            if problem.status is None or problem.status == 401 or problem.status in BUSY:
                raise
            raise Refused("%s, for the tool %s" % (problem, name), 0, problem.status) from None
        except Refused as problem:
            problem.ran = problem.status < 300 and problem.code not in UNRUN
            raise

    def call(self, name, args):
        """One tool's answer (said: its texts as they came, where it answered in text), a table: its structured content, else its text read as JSON, else {"text": it, "result": it}. Each call has
        the whole of the time allowed."""
        self.until = self.clock() + self.timeout
        try:
            got = self._run(name, args)
        except Refused as problem:
            if problem.code != MISMATCH:
                raise
            try:                                  # refused before the tool ran: asked again as its schema wants it
                schema = (self.schemas or self.tools()).get(name)
            except Lost as second:
                raise Down(str(second)) from None
            got = self._run(name, args, _mirrored(schema, args))
        if got.get("resultType", "complete") != "complete":
            raise Refused("the tool %s asks for something more before it answers, and nobody is there to give it" % name)
        texts = [c["text"] for c in got.get("content") or () if isinstance(c, dict) and c.get("type") == "text"
                 and isinstance(c.get("text"), str)]
        text = "\n".join(texts)
        if got.get("isError"):
            raise Refused("the tool %s refused it: %s" % (name, self.clean(text or "no reason given")), ran=True)
        whole = got.get("structuredContent")
        self.said = None if whole is not None and not (
            isinstance(whole, dict) and set(whole) == {"result"} and isinstance(whole["result"], str)) else (
            [whole["result"]] if whole else texts)
        if isinstance(whole, dict):
            if set(whole) != {"result"} or not isinstance(whole["result"], str):
                return whole
            text = whole["result"]                # a tool that answers in one text, wrapped by its library
        elif whole is not None:
            return {"result": whole}
        elif not texts:                           # a library's empty list (it sends a text for each row); else no answer
            return {} if got.get("content") else {"text": "", "result": []}         # that can be read: no path is in it
        read = _read(text)
        if read is None and len(texts) > 1:
            rows = [_read(t) for t in texts]
            read = rows if all(isinstance(r, dict) for r in rows) else None
        return read if isinstance(read, dict) else {"result": read} if isinstance(read, list) else {"text": text, "result": text}
