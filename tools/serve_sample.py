#!/usr/bin/env python3
"""Dev server for the fleet monitor front end (WO-57 step 2).

Serves static/ at / and /static/..., and GET /api/snapshot returns
design/fleet-monitor-handoff/sample-snapshot.json untouched. Binds 127.0.0.1 only.
Read-only: writes no file. Nothing else (no SSE, no POST) until later steps.

    python3 tools/serve_sample.py [--port 8765]
"""
import argparse
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
STATIC = os.path.join(ROOT, "static")
SNAPSHOT = os.path.join(ROOT, "design", "fleet-monitor-handoff", "sample-snapshot.json")
HOST = "127.0.0.1"

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


def resolve_static(rel):
    """Map a URL-relative path to a file inside static/, or None. Refuses traversal and symlink escapes."""
    if "\x00" in rel or "\\" in rel:
        return None
    parts = [p for p in rel.split("/") if p != ""]
    if any(p in (".", "..") for p in parts):
        return None
    path = os.path.realpath(os.path.join(STATIC, *parts))
    if path != STATIC and not path.startswith(STATIC + os.sep):
        return None
    return path if os.path.isfile(path) else None


class Handler(BaseHTTPRequestHandler):
    server_version = "FleetSample/2"

    def _send(self, code, body, ctype, head=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _file(self, path, head):
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "text/javascript"):
            ctype += "; charset=utf-8"
        with open(path, "rb") as f:
            self._send(200, f.read(), ctype, head)

    def _handle(self, head):
        raw = urlsplit(self.path).path
        if "%2f" in raw.lower() or "%5c" in raw.lower() or "%00" in raw:
            return self._send(400, b"bad path\n", "text/plain; charset=utf-8", head)
        path = unquote(raw)
        if path == "/api/snapshot":
            with open(SNAPSHOT, "rb") as f:
                return self._send(200, f.read(), "application/json; charset=utf-8", head)
        if path == "/":
            target = resolve_static("index.html")
        elif path.startswith("/static/"):
            target = resolve_static(path[len("/static/"):])
        else:
            target = None
        if target is None:
            return self._send(404, b"not found\n", "text/plain; charset=utf-8", head)
        self._file(target, head)

    def do_GET(self):
        self._handle(False)

    def do_HEAD(self):
        self._handle(True)

    def _no(self):
        self._send(405, b"method not allowed\n", "text/plain; charset=utf-8")

    do_POST = do_PUT = do_DELETE = do_PATCH = _no

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def make_server(port=8765):
    return ThreadingHTTPServer((HOST, port), Handler)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    srv = make_server(args.port)
    print("serving on http://localhost:%d (bound %s)" % (srv.server_address[1], HOST), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
