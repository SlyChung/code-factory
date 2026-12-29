"""An invented tracker for the tests (v2.0.0, part 5): an MCP server over HTTP on this machine's own address, with a list of
tasks. It speaks 2026-07-28 or, told `legacy`, 2025-11-25 with a session; answers in JSON or, told `stream`, as an event
stream; and fails in the ways a real one does."""
import http.server
import json
import threading
import time

KEY = "an-invented-key"
SETTINGS = """
[tracker]
adapter = "mcp"
url = "http://127.0.0.1:{port}/mcp"
{more}
[tracker.progress]
tool = "log"
args = {{ text = "{{text}}" }}

[tracker.notice]
tool = "add_task"
args = {{ title = "{{title}}", notes = "{{text}}\\n\\nref {{key}}", labels = ["factory"] }}
id = "task.id"
{find}
[tracker.takedown]
tool = "finish_task"
args = {{ id = "{{id}}", note = "settled" }}
"""
FIND = """
[tracker.notice.find]
tool = "find_tasks"
args = { text = "ref {key}" }
id = "tasks.0.id"
"""
INBOX = """
[tracker.deliveries]
tool = "find_tasks"
args = { label = "for-the-vault" }
list = "tasks"
id = "id"
title = "title"
by = "by"

[tracker.fetch]
tool = "get_task"
args = { id = "{id}" }
document = "task.notes"

[tracker.close]
tool = "finish_task"
args = { id = "{id}", note = "{line}" }
"""


def text(name):
    return {"type": "string", "description": name}


TOOLS = {
    "log": {"type": "object", "properties": {"text": text("the line")}, "required": ["text"], "additionalProperties": False},
    "add_task": {"type": "object", "properties": {"title": text("t"), "notes": text("n"), "labels": {"type": "array"}},
                 "required": ["title"], "additionalProperties": False},
    "finish_task": {"type": "object", "properties": {"id": text("i"), "note": text("n")}, "required": ["id"],
                    "additionalProperties": False},
    "find_tasks": {"type": "object", "properties": {"text": text("t"), "label": text("l")}, "additionalProperties": False},
    "get_task": {"type": "object", "properties": {"id": text("i")}, "required": ["id"], "additionalProperties": False},
}


class Tracker:
    """start() -> it answers; stop() -> nothing does, and its tasks stay. calls: every tool call that ran."""

    def __init__(self, legacy=False, stream=False):
        self.legacy, self.stream = legacy, stream
        self.tasks, self.lines, self.calls, self.asked = [], [], [], []
        self.delay = 0                       # seconds before a tool's answer
        self.lose = 0                        # this many answers never sent, the tool having run
        self.refuse = None                   # a tool's own refusal, said
        self.after = None                    # {a tool: its own error, said once its work is done}
        self.unrun = False                   # ... said by the server, before the tool ran
        self.status = None                   # an HTTP status answered instead of anything
        self.fails = {}                      # {a tool or a method: (HTTP status, JSON-RPC code)} answered for it
        self.slow_bye = 0                    # half seconds it takes to let an older session go
        self.before = None                   # called as each tool's call comes in
        self.closed_too = False              # its search finds closed tasks too
        self.wrap = False                    # its tools answer in one text, as a library wraps it
        self.mirror = False                  # the tool wants an argument in a header too
        self.no_id = False                   # it takes a task and does not say which it is
        self.port = 0
        self.server = None

    def start(self):
        me = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_DELETE(self):
                for _ in range(me.slow_bye):                          # a byte at a time
                    time.sleep(0.5)
                    try:
                        self.wfile.write(b"H")
                    except OSError:
                        return
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                try:
                    me.answer(self, body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, *a):
                pass

        self.server = Server(("127.0.0.1", self.port), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def open_tasks(self):
        return [t for t in self.tasks if not t["done"]]

    def answer(self, http, m):
        self.asked.append((m.get("method"), dict(http.headers)))
        if self.status:
            return self.send(http, self.status, {"jsonrpc": "2.0", "id": m.get("id")}, {"Location": "http://127.0.0.1:9/"})
        if http.headers.get("Authorization") != "Bearer " + KEY:
            return self.send(http, 401, {"error": "no"})
        method, p = m["method"], m.get("params") or {}

        def result(r, **headers):
            self.send(http, 200, {"jsonrpc": "2.0", "id": m["id"], "result": r}, headers)

        def error(code, said, status=400):
            self.send(http, status, {"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": code, "message": said}})
        if (p.get("name") or method) in self.fails:
            status, code = self.fails[p.get("name") or method]
            return error(code, "slow down", status)
        if self.legacy:
            if method == "initialize":
                return result({"protocolVersion": "2025-11-25", "capabilities": {}, "serverInfo": {"name": "x", "version": "1"}},
                              **{"Mcp-Session-Id": "s-1"})
            if http.headers.get("Mcp-Session-Id") != "s-1":
                return error(-32600, "Bad Request: Missing session ID")
            if method.startswith("notifications/"):
                return self.send(http, 202, None)
        else:
            if http.headers.get("MCP-Protocol-Version") != "2026-07-28" or http.headers.get("Mcp-Method") != method or (
                    "io.modelcontextprotocol/protocolVersion" not in p.get("_meta", {})):
                return error(-32020, "header mismatch")
            if method == "server/discover":
                return result({"resultType": "complete", "supportedVersions": ["2026-07-28"], "capabilities": {}})
        if method == "tools/list":
            tools = json.loads(json.dumps(TOOLS))
            if self.mirror:
                tools["add_task"]["properties"]["title"]["x-mcp-header"] = "Title"
            return result({"tools": [{"name": n, "inputSchema": s} for n, s in tools.items()]})
        if method != "tools/call":
            return error(-32601, "no such method", 404)
        name, args = p["name"], p["arguments"]
        if name not in TOOLS:
            return error(-32602, "no such tool")
        if self.mirror and name == "add_task" and "Mcp-Param-Title" not in http.headers:
            return error(-32020, "header mismatch: Mcp-Param-Title")
        time.sleep(self.delay)
        if self.before:
            self.before(name)
        if self.refuse and self.unrun:
            return error(-32602, self.refuse)
        if self.refuse:
            return result({"content": [{"type": "text", "text": self.refuse}], "isError": True})
        self.calls.append((name, args))
        got = self.run(name, args)
        if name in (self.after or ()):
            return result({"content": [{"type": "text", "text": self.after[name]}], "isError": True})
        if self.lose:
            self.lose -= 1
            http.connection.close()
            http.close_connection = True
            return None
        if self.wrap:
            return result({"content": [{"type": "text", "text": json.dumps(got)}],
                           "structuredContent": {"result": json.dumps(got)}})
        return result({"resultType": "complete", "content": [{"type": "text", "text": json.dumps(got)}]})

    def run(self, name, a):
        if name == "log":
            self.lines.append(a["text"])
            return {"ok": True}
        if name == "add_task":
            t = {"id": "T-%d" % (len(self.tasks) + 1), "title": a["title"], "notes": a.get("notes"), "done": False,
                 "labels": a.get("labels") or [], "by": "the factory", "said": None}
            self.tasks.append(t)
            return {"ok": True} if self.no_id else {"task": t}
        if name == "find_tasks":
            return {"tasks": [t for t in (self.tasks if self.closed_too else self.open_tasks()) if a.get("text", "") in (t["notes"] or "")
                              and ("label" not in a or a["label"] in t["labels"])]}
        t = next(t for t in self.tasks if t["id"] == a["id"])
        if name == "finish_task":
            t.update(done=True, said=a.get("note"))
        return {"task": t}

    def send(self, http, status, doc, headers=None):
        raw = b"" if doc is None else json.dumps(doc).encode()
        kind = "application/json"
        if self.stream and doc is not None and status == 200:
            kind = "text/event-stream"
            note = json.dumps({"jsonrpc": "2.0", "method": "notifications/progress", "params": {}}).encode()
            raw = b": hello\r\n\r\nevent: message\r\ndata: " + note + b"\r\n\r\ndata: " + raw + b"\r\n\r\n"
        http.send_response(status)
        http.send_header("Content-Type", kind)
        http.send_header("Content-Length", str(len(raw)))
        for k, v in (headers or {}).items():
            http.send_header(k, v)
        http.end_headers()
        http.wfile.write(raw)
